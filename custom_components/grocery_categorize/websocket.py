from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.websocket_api import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import CONF_TODO_ENTITY, DOMAIN, YAML_STORE_PREFIX
from .coordinator import GroceryCoordinator, loaded_coordinator
from .core.catalog import (
    DEFAULT_ICON,
    FALLBACK_ID,
    CatalogError,
    UnknownStore,
)

type Change = Callable[[GroceryCoordinator, dict[str, Any]], dict[str, Any] | None]


def _catalog_error(coordinator: GroceryCoordinator, err: CatalogError) -> HomeAssistantError:
    if isinstance(err, UnknownStore):
        return coordinator.unknown_store(str(err))
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key=err.translation_key,
        translation_placeholders=err.placeholders(),
    )


def _ui_store_id(store_id: str) -> str:
    if store_id.startswith(YAML_STORE_PREFIX):
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="yaml_store")
    return store_id


def _editor_state(coordinator: GroceryCoordinator) -> dict[str, Any]:
    catalog = coordinator.catalog.to_dict()
    return {
        "fallback": FALLBACK_ID,
        "default_icon": DEFAULT_ICON,
        "todo_entity": coordinator.config_entry.options[CONF_TODO_ENTITY],
        "last": coordinator.data.as_response() if coordinator.data else None,
        "sections": catalog["sections"],
        "products": catalog["products"],
        "stores": [
            {**asdict(store), "yaml": store.id.startswith(YAML_STORE_PREFIX)}
            for store in coordinator.stores()
        ],
    }


_COMMANDS: list[Any] = []


def _command(name: str, fields: dict[Any, Any]) -> Callable[[Change], Change]:
    def register(change: Change) -> Change:
        @websocket_api.require_admin
        @websocket_api.websocket_command({"type": f"{DOMAIN}/{name}", **fields})
        @websocket_api.async_response
        async def handler(
            hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
        ) -> None:
            coordinator = loaded_coordinator(hass)
            try:
                result = change(coordinator, msg)
            except CatalogError as err:
                raise _catalog_error(coordinator, err) from err
            await coordinator.async_catalog_changed()
            connection.send_result(msg["id"], result)

        _COMMANDS.append(handler)
        return change

    return register


@_command("section/save", {vol.Optional("section_id"): str, vol.Required("name"): str})
def _save_section(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> dict[str, Any]:
    catalog = coordinator.catalog
    if "section_id" in msg:
        catalog.rename_section(msg["section_id"], msg["name"])
        return {"id": msg["section_id"]}
    return {"id": catalog.add_section(msg["name"]).id}


@_command("section/delete", {vol.Required("section_id"): str, vol.Optional("move_to"): str})
def _delete_section(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> None:
    coordinator.catalog.delete_section(msg["section_id"], msg.get("move_to"))


@_command(
    "section/split",
    {
        vol.Required("section_id"): str,
        vol.Required("name"): str,
        vol.Required("products"): [str],
    },
)
def _split_section(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> dict[str, Any]:
    section = coordinator.catalog.split_section(msg["section_id"], msg["name"], msg["products"])
    return {"id": section.id}


@_command("section/reorder", {vol.Required("ids"): [str]})
def _reorder_sections(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> None:
    coordinator.catalog.reorder_sections(msg["ids"])


@_command(
    "product/save",
    {
        vol.Required("key"): str,
        vol.Required("aliases"): [str],
        vol.Required("section"): str,
        vol.Optional("previous_key"): str,
    },
)
def _save_product(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> None:
    coordinator.catalog.save_product(
        msg["key"], msg["aliases"], msg["section"], msg.get("previous_key")
    )


@_command("product/add_alias", {vol.Required("key"): str, vol.Required("alias"): str})
def _add_alias(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> None:
    coordinator.add_alias(msg["key"], msg["alias"])


@_command("product/delete", {vol.Required("key"): str})
def _delete_product(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> None:
    coordinator.catalog.delete_product(msg["key"])


@_command(
    "store/save",
    {
        vol.Optional("store_id"): str,
        vol.Required("name"): str,
        vol.Optional("icon", default=DEFAULT_ICON): str,
        vol.Optional("color"): vol.Any(str, None),
        vol.Required("sections"): [str],
    },
)
def _save_store(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> dict[str, Any]:
    store_id = _ui_store_id(msg["store_id"]) if "store_id" in msg else None
    store = coordinator.catalog.save_store(
        msg["name"], msg["sections"], msg["icon"], msg.get("color"), store_id
    )
    return {"id": store.id}


@_command("store/reorder", {vol.Required("ids"): [str]})
def _reorder_stores(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> None:
    coordinator.catalog.reorder_stores([_ui_store_id(store_id) for store_id in msg["ids"]])


@_command("store/delete", {vol.Required("store_id"): str})
def _delete_store(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> None:
    coordinator.catalog.delete_store(_ui_store_id(msg["store_id"]))


@_command("review/dismiss", {vol.Required("item"): str})
def _dismiss(coordinator: GroceryCoordinator, msg: dict[str, Any]) -> None:
    coordinator.dismissed.add(msg["item"].strip())


@websocket_api.websocket_command({"type": f"{DOMAIN}/subscribe"})
@callback
def _subscribe(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = loaded_coordinator(hass)

    def push() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], _editor_state(coordinator)))

    connection.subscriptions[msg["id"]] = coordinator.async_add_listener(push)
    connection.send_result(msg["id"])
    push()


@websocket_api.require_admin
@websocket_api.websocket_command({"type": f"{DOMAIN}/review"})
@websocket_api.async_response
async def _review(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    connection.send_result(msg["id"], await loaded_coordinator(hass).async_review())


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    for command in (_subscribe, _review, *_COMMANDS):
        websocket_api.async_register_command(hass, command)
