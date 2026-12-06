from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .catalog import FALLBACK_ID, Catalog, DuplicateForm, EmptyName, Product, Section
from .normalize import normalize


@dataclass(frozen=True, slots=True)
class ShippedProduct:
    key: str
    aliases: list[str]


@dataclass(frozen=True, slots=True)
class ShippedSection:
    key: str
    name: str
    products: list[ShippedProduct]


@dataclass(frozen=True, slots=True)
class Snapshot:
    language: str
    version: int
    sections: dict[str, str]
    products: dict[str, list[str]]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Snapshot:
        return cls(data["language"], data["version"], data["sections"], data["products"])

    def to_dict(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "version": self.version,
            "sections": self.sections,
            "products": self.products,
        }


@dataclass(frozen=True, slots=True)
class ShippedData:
    language: str
    version: int
    fallback: str
    sections: list[ShippedSection]

    @classmethod
    def load(cls, path: Path) -> ShippedData:
        return cls.from_dict(path.stem, json.loads(path.read_text(encoding="utf-8")))

    @classmethod
    def from_dict(cls, language: str, data: dict[str, Any]) -> ShippedData:
        shipped = cls(
            language,
            data["version"],
            data["fallback"],
            [
                ShippedSection(
                    section["key"],
                    section["name"],
                    [ShippedProduct(key, aliases) for key, *aliases in section["products"]],
                )
                for section in data["sections"]
            ],
        )
        shipped._validate()
        return shipped

    def snapshot(self) -> Snapshot:
        return Snapshot(
            self.language,
            self.version,
            {section.key: section.name for section in self.sections},
            {
                product.key: product.aliases
                for section in self.sections
                for product in section.products
            },
        )

    def _validate(self) -> None:
        if not self.fallback.strip():
            raise EmptyName(self.fallback)
        names = Catalog.empty(self.fallback)
        keys: set[str] = set()
        owners: dict[str, str] = {}
        for section in self.sections:
            if not section.key.strip() or section.key in keys:
                raise EmptyName(section.key)
            keys.add(section.key)
            names.add_section(section.name)
            for product in section.products:
                for form in (product.key, *product.aliases):
                    normalized = normalize(form)
                    if not normalized:
                        raise EmptyName(form)
                    if normalized in owners:
                        raise DuplicateForm(form, owners[normalized])
                    owners[normalized] = product.key


def merge(catalog: Catalog, shipped: ShippedData, snapshot: Snapshot | None) -> Snapshot:
    if snapshot is None and catalog.section_named(shipped.fallback) is None:
        catalog.rename_section(FALLBACK_ID, shipped.fallback)
    applied_sections = snapshot.sections if snapshot else {}
    applied_products = snapshot.products if snapshot else {}
    forms = {normalize(form) for product in catalog.products for form in product.forms}
    by_origin = {product.origin: product for product in catalog.products if product.origin}
    by_key = {p.key.casefold(): p for p in catalog.products if p.origin is None}

    for file_section in shipped.sections:
        section = _section_for(catalog, file_section, applied_sections)

        for file_product in file_section.products:
            product = by_origin.get(file_product.key) or by_key.get(file_product.key.casefold())
            if product is not None:
                product.origin = file_product.key
                applied = {normalize(alias) for alias in applied_products.get(file_product.key, [])}
                aliases = [a for a in file_product.aliases if normalize(a) not in applied]
                product.aliases.extend(_claim_free(aliases, forms))
            elif file_product.key in applied_products or section is None:
                continue
            elif normalize(file_product.key) not in forms:
                forms.add(normalize(file_product.key))
                product = Product(
                    file_product.key,
                    _claim_free(file_product.aliases, forms),
                    section.id,
                    origin=file_product.key,
                )
                catalog.products.append(product)

    return shipped.snapshot()


def _claim_free(aliases: list[str], forms: set[str]) -> list[str]:
    free = []
    for alias in aliases:
        normalized = normalize(alias)
        if normalized not in forms:
            forms.add(normalized)
            free.append(alias)
    return free


def _section_for(
    catalog: Catalog, file_section: ShippedSection, applied: dict[str, str]
) -> Section | None:
    key, name = file_section.key, file_section.name
    section = next((s for s in catalog.sections if s.origin == key), None)
    if section is None and key not in applied:
        section = catalog.section_named(name) or catalog.add_section(name)
        section.origin = section.origin or key
    elif section is not None and applied.get(key, name) != name and section.name == applied[key]:
        taken = catalog.section_named(name)
        if taken is None or taken is section:
            section.name = name
    return section
