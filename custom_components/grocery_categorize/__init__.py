from __future__ import annotations

from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .const import CONF_TODO_ENTITY, DOMAIN, SUPPORTED_TODO_PLATFORMS
from .coordinator import GroceryConfigEntry, GroceryCoordinator, grocery_store
from .issues import async_sync_issues
from .panel import async_register_panel, async_register_static_path, async_remove_panel
from .services import async_setup_services
from .websocket import async_setup_websocket
from .yaml_config import CONFIG_SCHEMA, DATA_YAML, YamlConfig

__all__ = ["CONFIG_SCHEMA"]

PLATFORMS = [Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    yaml = hass.data[DATA_YAML] = YamlConfig.from_config(config.get(DOMAIN, {}))
    async_setup_services(hass)
    async_setup_websocket(hass)
    await async_register_static_path(hass)
    if CONF_TODO_ENTITY in yaml.settings and not hass.config_entries.async_entries(DOMAIN):
        hass.async_create_task(
            hass.config_entries.flow.async_init(
                DOMAIN, context={"source": SOURCE_IMPORT}, data=yaml.settings
            )
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: GroceryConfigEntry) -> bool:
    yaml = hass.data[DATA_YAML]
    if yaml.settings:
        hass.config_entries.async_update_entry(entry, options={**entry.options, **yaml.settings})
    todo_entity = er.async_get(hass).async_get(entry.options[CONF_TODO_ENTITY])
    if todo_entity and todo_entity.platform not in SUPPORTED_TODO_PLATFORMS:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="unsupported_todo",
            translation_placeholders={"entity_id": todo_entity.entity_id},
        )
    coordinator = GroceryCoordinator(hass, entry, yaml.stores)
    await coordinator.async_load()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_register_panel(hass)
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GroceryConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    async_remove_panel(hass)
    await entry.runtime_data.async_flush()
    async_sync_issues(hass, {})
    return True


async def async_remove_entry(hass: HomeAssistant, entry: GroceryConfigEntry) -> None:
    await grocery_store(hass).async_remove()


async def _options_updated(hass: HomeAssistant, entry: GroceryConfigEntry) -> None:
    await entry.runtime_data.async_options_updated()
