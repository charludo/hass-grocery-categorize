from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_SHIPPED_DATA,
    CONF_THRESHOLD,
    CONF_TODO_ENTITY,
    DEFAULT_SHIPPED_DATA,
    DOMAIN,
    REVIEW_CANDIDATES,
    SAVE_DELAY,
    STORAGE_VERSION,
    YAML_STORE_PREFIX,
)
from .core.catalog import Catalog, name_key
from .core.catalog import Store as CatalogStore
from .core.classifier import DEFAULT_THRESHOLD, Classifier
from .core.listing import ListingTexts, render
from .core.seed import Snapshot, merge
from .issues import DUPLICATE_STORE, YAML_UNKNOWN_SECTION, Issue, async_sync_issues
from .shipped import LANGUAGES, language_with_data, load
from .texts import async_texts
from .yaml_config import YamlStore

_LOGGER = logging.getLogger(__name__)

type GroceryConfigEntry = ConfigEntry[GroceryCoordinator]


def grocery_store(hass: HomeAssistant) -> Store[dict[str, Any]]:
    return Store(hass, STORAGE_VERSION, DOMAIN)


def loaded_coordinator(hass: HomeAssistant) -> GroceryCoordinator:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
    return entries[0].runtime_data


@dataclass(frozen=True, slots=True)
class Last:
    store: str
    generated_at: datetime
    count: int
    markdown: str
    unknown: list[str]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Last:
        return cls(
            data["store"],
            datetime.fromisoformat(data["generated_at"]),
            data["count"],
            data["markdown"],
            data["unknown"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "store": self.store,
            "generated_at": self.generated_at.isoformat(),
            "count": self.count,
            "markdown": self.markdown,
            "unknown": self.unknown,
        }

    def attributes(self) -> dict[str, Any]:
        return {
            "store": self.store,
            "generated_at": self.generated_at.isoformat(),
            "markdown": self.markdown,
        }

    def as_response(self) -> dict[str, Any]:
        return {**self.attributes(), "count": self.count}


class GroceryCoordinator(DataUpdateCoordinator[Last | None]):
    config_entry: GroceryConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: GroceryConfigEntry, yaml_stores: list[YamlStore]
    ) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN)
        self.yaml_stores = yaml_stores
        self.catalog = Catalog()
        self.snapshot: Snapshot | None = None
        self.classifier = Classifier(self.catalog)
        self.dismissed: set[str] = set()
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
            if stored["last"]:
                self.data = Last.from_dict(stored["last"])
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
        if self.data is not None:
            try:
                await self._async_render(self.data.store)
                return
            except HomeAssistantError as err:
                _LOGGER.warning("Couldn't render %s again: %s", self.data.store, err)
        self.async_update_listeners()

    async def async_render(self, store_name: str) -> dict[str, Any]:
        self.dismissed.clear()
        return await self._async_render(store_name)

    async def async_review(self) -> dict[str, Any]:
        items = await self._async_items()
        last_unknown = self.data.unknown if self.data else []
        return await self.hass.async_add_executor_job(self._review, items, last_unknown)

    def _review(self, items: list[str], last_unknown: list[str]) -> dict[str, Any]:
        matches = self.classifier.classify([*items, *last_unknown])
        current = {item.strip() for item in items}
        unmatched = {
            m.item: m for m in matches if m.product is None and m.item not in self.dismissed
        }
        return {
            "unmatched": [
                {
                    "item": item,
                    "score": match.score,
                    "candidates": [
                        {"product": c.product, "section": c.section, "score": c.score}
                        for c in self.classifier.candidates(item, REVIEW_CANDIDATES)
                    ],
                }
                for item, match in unmatched.items()
            ],
            "matched": [
                {
                    "item": m.item,
                    "product": m.product,
                    "section": m.section,
                    "score": m.score,
                    "close_call": self.classifier.is_close_call(m),
                }
                for m in matches
                if m.product is not None and m.item in current
            ],
        }

    async def _async_render(self, store_name: str) -> dict[str, Any]:
        store = self._store_named(store_name)
        texts = await async_texts(self.hass)
        items = await self._async_items()
        matches = await self.hass.async_add_executor_job(self.classifier.classify, items)
        now = dt_util.now()
        listing = render(
            matches,
            store,
            self.catalog,
            now.date(),
            ListingTexts(texts["no_items"], texts["not_at"]),
        )
        last = Last(store.name, now, listing.count, listing.markdown, listing.unknown)
        self.async_set_updated_data(last)
        self._save()
        return last.as_response()

    def stores(self) -> list[CatalogStore]:
        yaml = [store for store, _ in self._resolved_yaml_stores()]
        taken = {name_key(store.name) for store in yaml}
        return yaml + [s for s in self.catalog.stores if name_key(s.name) not in taken]

    def _store_named(self, name: str) -> CatalogStore:
        for store in self.stores():
            if name_key(store.name) == name_key(name):
                return store
        raise self.unknown_store(name)

    def add_alias(self, key: str, alias: str) -> None:
        product = self.catalog.product(key)
        if not self.classifier.is_exact(alias, product.key):
            self.catalog.save_product(
                product.key, [*product.aliases, alias], product.section, product.key
            )

    def unknown_store(self, name: str) -> ServiceValidationError:
        return ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="unknown_store",
            translation_placeholders={
                "store": name,
                "stores": ", ".join(store.name for store in self.stores()) or "-",
            },
        )

    def _resolved_yaml_stores(self) -> list[tuple[CatalogStore, list[str]]]:
        resolved = []
        for yaml in self.yaml_stores:
            found = {name: self.catalog.section_named(name) for name in yaml.sections}
            store = CatalogStore(
                f"{YAML_STORE_PREFIX}{name_key(yaml.name)}",
                yaml.name,
                [section.id for section in found.values() if section],
                yaml.icon,
                yaml.color,
            )
            resolved.append((store, [name for name, section in found.items() if not section]))
        return resolved

    async def _async_items(self) -> list[str]:
        entity_id = self.config_entry.options[CONF_TODO_ENTITY]
        try:
            response = await self.hass.services.async_call(
                "todo",
                "get_items",
                {"entity_id": entity_id, "status": "needs_action"},
                blocking=True,
                return_response=True,
            )
        except HomeAssistantError as err:
            raise self._todo_unavailable(entity_id) from err
        if not response or entity_id not in response:
            raise self._todo_unavailable(entity_id)
        return [item["summary"] for item in response[entity_id]["items"] if item.get("summary")]

    @staticmethod
    def _todo_unavailable(entity_id: str) -> HomeAssistantError:
        return HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="todo_unavailable",
            translation_placeholders={"entity_id": entity_id},
        )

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
        self._sync_issues()

    def _sync_issues(self) -> None:
        wanted: dict[str, Issue] = {}
        resolved = self._resolved_yaml_stores()
        for store, unknown in resolved:
            if unknown:
                wanted[f"{YAML_UNKNOWN_SECTION}_{store.id}"] = Issue(
                    YAML_UNKNOWN_SECTION, {"store": store.name, "sections": ", ".join(unknown)}
                )
        yaml_names = {name_key(store.name) for store, _ in resolved}
        for store in self.catalog.stores:
            if name_key(store.name) in yaml_names:
                wanted[f"{DUPLICATE_STORE}_{store.id}"] = Issue(
                    DUPLICATE_STORE, {"store": store.name}
                )
        async_sync_issues(self.hass, wanted)

    def _payload(self) -> dict[str, Any]:
        return {
            **self.catalog.to_dict(),
            "shipped": self.snapshot.to_dict() if self.snapshot else None,
            "last": self.data.to_dict() if self.data else None,
        }

    def _save(self) -> None:
        self._store.async_delay_save(self._payload, SAVE_DELAY)
