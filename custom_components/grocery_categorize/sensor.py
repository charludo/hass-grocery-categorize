from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GroceryConfigEntry, GroceryCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GroceryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([ShoppingListSensor(entry.runtime_data)])


class ShoppingListSensor(CoordinatorEntity[GroceryCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "shopping_list"

    def __init__(self, coordinator: GroceryCoordinator) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_shopping_list"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            entry_type=DeviceEntryType.SERVICE,
            name=coordinator.config_entry.title,
        )

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.count if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        last = self.coordinator.data
        return last.attributes() if last else None
