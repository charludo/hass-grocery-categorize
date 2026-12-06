from __future__ import annotations

import secrets
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from typing import Any

from .normalize import normalize

FALLBACK_ID = "fallback"
DEFAULT_ICON = "mdi:cart-outline"


class CatalogError(Exception):
    translation_key: str

    def placeholders(self) -> dict[str, str]:
        return {"name": str(self)}


class DuplicateForm(CatalogError):
    translation_key = "duplicate_form"

    def __init__(self, form: str, owner: str) -> None:
        super().__init__(f"{form!r} is already a form of {owner!r}")
        self.form = form
        self.owner = owner

    def placeholders(self) -> dict[str, str]:
        return {"form": self.form, "product": self.owner}


class DuplicateName(CatalogError):
    translation_key = "duplicate_name"


class EmptyName(CatalogError):
    translation_key = "empty_name"


class FallbackSection(CatalogError):
    translation_key = "fallback_section"


class NoProducts(CatalogError):
    translation_key = "no_products"


class UnknownSection(CatalogError):
    translation_key = "unknown_section"


class UnknownProduct(CatalogError):
    translation_key = "unknown_product"


class UnknownStore(CatalogError):
    pass


@dataclass(slots=True)
class Section:
    id: str
    name: str
    origin: str | None = None


@dataclass(slots=True)
class Product:
    key: str
    aliases: list[str]
    section: str
    origin: str | None = None

    @property
    def forms(self) -> list[str]:
        return [self.key, *self.aliases]


@dataclass(slots=True)
class Store:
    id: str
    name: str
    sections: list[str]
    icon: str = DEFAULT_ICON
    color: str | None = None


def name_key(name: str) -> str:
    return name.strip().casefold()


def _new_id() -> str:
    return secrets.token_hex(4)


@dataclass(slots=True)
class Catalog:
    sections: list[Section] = field(default_factory=list)
    products: list[Product] = field(default_factory=list)
    stores: list[Store] = field(default_factory=list)

    @classmethod
    def empty(cls, fallback_name: str) -> Catalog:
        return cls(sections=[Section(FALLBACK_ID, fallback_name)])

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Catalog:
        catalog = cls(
            sections=[Section(**section) for section in data["sections"]],
            products=[Product(**product) for product in data["products"]],
            stores=[Store(**store) for store in data["stores"]],
        )
        catalog.validate()
        return catalog

    def to_dict(self) -> dict[str, Any]:
        return {
            "sections": [asdict(section) for section in self.sections],
            "products": [asdict(product) for product in self.products],
            "stores": [asdict(store) for store in self.stores],
        }

    def validate(self) -> None:
        if all(section.id != FALLBACK_ID for section in self.sections):
            raise UnknownSection(FALLBACK_ID)
        section_ids = {section.id for section in self.sections}
        _require_unique_names(section.name for section in self.sections)
        _require_unique_names(store.name for store in self.stores)
        forms: dict[str, str] = {}
        for product in self.products:
            if product.section not in section_ids:
                raise UnknownSection(product.section)
            for form in product.forms:
                self._claim(forms, form, product.key)
        for store in self.stores:
            for section_id in store.sections:
                if section_id not in section_ids:
                    raise UnknownSection(section_id)

    def section(self, section_id: str) -> Section:
        for section in self.sections:
            if section.id == section_id:
                return section
        raise UnknownSection(section_id)

    def section_named(self, name: str) -> Section | None:
        return next((s for s in self.sections if name_key(s.name) == name_key(name)), None)

    def product(self, key: str) -> Product:
        for product in self.products:
            if product.key == key:
                return product
        raise UnknownProduct(key)

    def store(self, store_id: str) -> Store:
        for store in self.stores:
            if store.id == store_id:
                return store
        raise UnknownStore(store_id)

    def add_section(self, name: str, origin: str | None = None) -> Section:
        self._check_section_name(name)
        section = Section(_new_id(), name.strip(), origin)
        self.sections.append(section)
        return section

    def rename_section(self, section_id: str, name: str) -> None:
        section = self.section(section_id)
        self._check_section_name(name, ignore=section)
        section.name = name.strip()

    def reorder_sections(self, ids: list[str]) -> None:
        if sorted(ids) != sorted(section.id for section in self.sections):
            raise UnknownSection(", ".join(ids))
        order = {section_id: index for index, section_id in enumerate(ids)}
        self.sections.sort(key=lambda section: order[section.id])

    def delete_section(self, section_id: str, move_to: str | None = None) -> None:
        if section_id == FALLBACK_ID:
            raise FallbackSection(section_id)
        section = self.section(section_id)
        if move_to is not None:
            if move_to == section_id:
                raise UnknownSection(move_to)
            self.section(move_to)
            for product in self.products:
                if product.section == section_id:
                    product.section = move_to
        else:
            self.products = [p for p in self.products if p.section != section_id]
        for store in self.stores:
            store.sections = [s for s in store.sections if s != section_id]
        self.sections.remove(section)

    def split_section(self, section_id: str, name: str, keys: list[str]) -> Section:
        if section_id == FALLBACK_ID:
            raise FallbackSection(section_id)
        if not keys:
            raise NoProducts(name)
        source = self.section(section_id)
        moving = [self.product(key) for key in keys]
        if any(product.section != section_id for product in moving):
            raise UnknownProduct(", ".join(keys))
        self._check_section_name(name)
        section = Section(_new_id(), name.strip())
        self.sections.insert(self.sections.index(source) + 1, section)
        for product in moving:
            product.section = section.id
        for store in self.stores:
            if section_id in store.sections:
                store.sections.insert(store.sections.index(section_id) + 1, section.id)
        return section

    def save_product(
        self,
        key: str,
        aliases: list[str],
        section: str,
        previous_key: str | None = None,
        origin: str | None = None,
    ) -> Product:
        self.section(section)
        key = key.strip()
        aliases = [alias.strip() for alias in aliases if alias.strip()]
        existing = self.product(previous_key) if previous_key else None
        forms: dict[str, str] = {}
        for other in self.products:
            if other is not existing:
                for form in other.forms:
                    self._claim(forms, form, other.key)
        for form in (key, *aliases):
            self._claim(forms, form, key)
        if existing is None:
            existing = Product(key, aliases, section, origin)
            self.products.append(existing)
        else:
            existing.key, existing.aliases, existing.section = key, aliases, section
        return existing

    def delete_product(self, key: str) -> None:
        self.products.remove(self.product(key))

    def save_store(
        self,
        name: str,
        sections: list[str],
        icon: str = DEFAULT_ICON,
        color: str | None = None,
        store_id: str | None = None,
    ) -> Store:
        for section_id in sections:
            self.section(section_id)
        existing = self.store(store_id) if store_id else None
        _require_unique_names(
            [store.name for store in self.stores if store is not existing] + [name]
        )
        if existing is None:
            existing = Store(_new_id(), name.strip(), sections, icon, color)
            self.stores.append(existing)
        else:
            existing.name = name.strip()
            existing.sections, existing.icon, existing.color = sections, icon, color
        return existing

    def reorder_stores(self, ids: list[str]) -> None:
        if sorted(ids) != sorted(store.id for store in self.stores):
            raise UnknownStore(", ".join(ids))
        order = {store_id: index for index, store_id in enumerate(ids)}
        self.stores.sort(key=lambda store: order[store.id])

    def delete_store(self, store_id: str) -> None:
        self.stores.remove(self.store(store_id))

    def _check_section_name(self, name: str, ignore: Section | None = None) -> None:
        _require_unique_names([s.name for s in self.sections if s is not ignore] + [name])

    @staticmethod
    def _claim(forms: dict[str, str], form: str, owner: str) -> None:
        normalized = normalize(form)
        if not normalized:
            raise EmptyName(form)
        if normalized in forms:
            raise DuplicateForm(form, forms[normalized])
        forms[normalized] = owner


def _require_unique_names(names: Iterable[str]) -> None:
    seen = set()
    for name in names:
        if not name.strip():
            raise EmptyName(name)
        if name_key(name) in seen:
            raise DuplicateName(name)
        seen.add(name_key(name))
