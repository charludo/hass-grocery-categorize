import importlib
import json
import logging
from pathlib import Path

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

DOMAIN = "grocery_categorize"
PACKAGE = Path(__file__).resolve().parents[1] / "custom_components" / DOMAIN
LIST = "todo.shopping_list"


def module(name: str):
    return importlib.import_module(f"custom_components.grocery_categorize.{name}")


async def add_entry(hass, options=None, *, yaml=None, loaded=True) -> ConfigEntry:
    if yaml is not None:
        assert await async_setup_component(hass, DOMAIN, {DOMAIN: yaml})
    entry = ConfigEntry(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="Grocery Categorize",
        data={},
        options={"todo_entity": LIST, "shipped_data": False, **(options or {})},
        source="user",
        unique_id=None,
        discovery_keys={},
        subentries_data=None,
    )
    await hass.config_entries.async_add(entry)
    await hass.async_block_till_done()
    if loaded:
        assert entry.state is ConfigEntryState.LOADED
    return entry


def section_id(coordinator, name):
    return coordinator.catalog.section_named(name).id


def add_todo(hass, platform, name):
    er.async_get(hass).async_get_or_create("todo", platform, name, suggested_object_id=name)
    return f"todo.{name}"


async def add_list(hass, name="Shopping list", items=()) -> str:
    result = await hass.config_entries.flow.async_init(
        "local_todo", context={"source": "user"}, data={"todo_list_name": name}
    )
    entity_id = er.async_get(hass).async_get_entity_id(
        "todo", "local_todo", result["result"].entry_id
    )
    for item in items:
        await hass.services.async_call(
            "todo", "add_item", {"entity_id": entity_id, "item": item}, blocking=True
        )
    return entity_id


async def render(hass, store):
    return await hass.services.async_call(
        DOMAIN, "render", {"store": store}, blocking=True, return_response=True
    )


def add_store(coordinator, name, sections):
    ids = [section_id(coordinator, section) for section in sections]
    return coordinator.catalog.save_store(name, ids)


class Client:
    def __init__(self, hass, user):
        from homeassistant.components.websocket_api import ActiveConnection

        self.hass = hass
        self.messages = []
        self.connection = ActiveConnection(
            logging.getLogger(__name__), hass, self._receive, user, None, None
        )
        self.last_id = 0

    @classmethod
    async def create(cls, hass, admin=True):
        group = "system-admin" if admin else "system-users"
        user = await hass.auth.async_create_user("tester", group_ids=[group])
        return cls(hass, user)

    def _receive(self, message):
        self.messages.append(json.loads(message) if isinstance(message, bytes | str) else message)

    async def call(self, type_, **data):
        self.last_id += 1
        self.connection.async_handle({"id": self.last_id, "type": f"{DOMAIN}/{type_}", **data})
        await self.hass.async_block_till_done(wait_background_tasks=True)
        return next(m for m in self.messages if m["type"] == "result" and m["id"] == self.last_id)

    def events(self):
        return [m["event"] for m in self.messages if m["type"] == "event"]
