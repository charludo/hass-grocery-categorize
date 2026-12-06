from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import entity_registry as er

from .const import CONF_TODO_ENTITY, DOMAIN, SUPPORTED_TODO_PLATFORMS
from .coordinator import GroceryConfigEntry, GroceryCoordinator, grocery_store


async def async_setup_entry(hass: HomeAssistant, entry: GroceryConfigEntry) -> bool:
    todo_entity = er.async_get(hass).async_get(entry.options[CONF_TODO_ENTITY])
    if todo_entity and todo_entity.platform not in SUPPORTED_TODO_PLATFORMS:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="unsupported_todo",
            translation_placeholders={"entity_id": todo_entity.entity_id},
        )
    coordinator = GroceryCoordinator(hass, entry)
    await coordinator.async_load()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GroceryConfigEntry) -> bool:
    await entry.runtime_data.async_flush()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: GroceryConfigEntry) -> None:
    await grocery_store(hass).async_remove()


async def _options_updated(hass: HomeAssistant, entry: GroceryConfigEntry) -> None:
    await entry.runtime_data.async_options_updated()
