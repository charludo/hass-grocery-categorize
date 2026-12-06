from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_SHIPPED_DATA,
    CONF_THRESHOLD,
    DEFAULT_SHIPPED_DATA,
    DOMAIN,
    SAVE_DELAY,
    STORAGE_VERSION,
)
from .core.catalog import Catalog
from .core.classifier import DEFAULT_THRESHOLD, Classifier
from .core.seed import Snapshot, merge
from .shipped import LANGUAGES, language_with_data, load
from .texts import async_texts
from .yaml_config import YamlStore

_LOGGER = logging.getLogger(__name__)

type GroceryConfigEntry = ConfigEntry[GroceryCoordinator]


def grocery_store(hass: HomeAssistant) -> Store[dict[str, Any]]:
    return Store(hass, STORAGE_VERSION, DOMAIN)


class GroceryCoordinator(DataUpdateCoordinator[None]):
    config_entry: GroceryConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: GroceryConfigEntry, yaml_stores: list[YamlStore]
    ) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN)
        self.yaml_stores = yaml_stores
        self.catalog = Catalog()
        self.snapshot: Snapshot | None = None
        self.classifier = Classifier(self.catalog)
        self._store = grocery_store(hass)

    async def async_load(self) -> None:
        stored = await self._store.async_load()
        if stored is None:
            texts = await async_texts(self.hass)
            self.catalog = Catalog.empty(texts["fallback_section"])
        else:
            self.catalog = Catalog.from_dict(stored)
            if stored["shipped"]:
                self.snapshot = Snapshot.from_dict(stored["shipped"])
        await self._sync_shipped()
        await self._rebuild()
        self._save()

    async def async_flush(self) -> None:
        await self._store.async_save(self._payload())

    async def async_options_updated(self) -> None:
        await self._sync_shipped()
        await self.async_catalog_changed()

    async def async_catalog_changed(self) -> None:
        await self._rebuild()
        self._save()

    async def _sync_shipped(self) -> None:
        if not self.config_entry.options.get(CONF_SHIPPED_DATA, DEFAULT_SHIPPED_DATA):
            return
        language = self.snapshot.language if self.snapshot else language_with_data(self.hass)
        if language not in LANGUAGES:
            return
        shipped = await self.hass.async_add_executor_job(load, language)
        if self.snapshot is None or self.snapshot.version != shipped.version:
            self.snapshot = merge(self.catalog, shipped, self.snapshot)

    async def _rebuild(self) -> None:
        threshold = self.config_entry.options.get(CONF_THRESHOLD, DEFAULT_THRESHOLD)
        self.classifier = await self.hass.async_add_executor_job(
            Classifier, self.catalog, threshold
        )

    def _payload(self) -> dict[str, Any]:
        return {
            **self.catalog.to_dict(),
            "shipped": self.snapshot.to_dict() if self.snapshot else None,
        }

    def _save(self) -> None:
        self._store.async_delay_save(self._payload, SAVE_DELAY)
