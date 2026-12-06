from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date as Date

from .catalog import FALLBACK_ID, Catalog, Store
from .classifier import Match
from .normalize import normalize

MIN_COMPOUND_KEY = 4
MIN_COMPOUND_EXTRA = 3


@dataclass(frozen=True, slots=True)
class ListingTexts:
    no_items: str
    not_at: str


@dataclass(frozen=True, slots=True)
class Listing:
    count: int
    markdown: str
    unknown: list[str]


def render(
    matches: list[Match], store: Store, catalog: Catalog, date: Date, texts: ListingTexts
) -> Listing:
    in_store = set(store.sections)
    groups: dict[str, dict[tuple[bool, str], list[Match]]] = {}
    elsewhere: set[str] = set()
    unknown = []
    for match in matches:
        if match.product is None:
            unknown.append(match.item)
        section_id = match.section or FALLBACK_ID
        if section_id not in in_store:
            if match.product is not None:
                elsewhere.add(catalog.section(section_id).name)
            continue
        verbatim = match.product is None or _is_compound(match.item, match.product)
        name = normalize(match.item if verbatim else match.product)
        groups.setdefault(section_id, {}).setdefault((verbatim, name), []).append(match)

    lines = [f"*{date.isoformat()}*  ", f"*{store.name}*  ", "<br/>"]
    count = 0
    if not matches:
        lines.append(texts.no_items)
    for section_id in store.sections:
        if section_id not in groups:
            continue
        lines.append(f"### {catalog.section(section_id).name}")
        labels = sorted((_label(group) for group in groups[section_id].values()), key=normalize)
        lines.extend(f"{label}  " for label in labels)
        lines.append("<br/>")
        count += len(groups[section_id])
    if elsewhere:
        lines.append(texts.not_at.format(store=store.name, sections=", ".join(sorted(elsewhere))))
    return Listing(count, "\n".join(lines).rstrip() + "\n", unknown)


def _is_compound(item: str, key: str) -> bool:
    folded_item, folded_key = normalize(item), normalize(key)
    return (
        " " not in item.strip()
        and len(folded_key) >= MIN_COMPOUND_KEY
        and folded_key in folded_item
        and len(folded_item) - len(folded_key) >= MIN_COMPOUND_EXTRA
    )


def _label(group: list[Match]) -> str:
    inputs = _distinct(match.item for match in group)
    first = group[0]
    if first.product is None:
        return inputs[0]
    if _is_compound(first.item, first.product):
        return inputs[0].title()
    if {normalize(item) for item in inputs} == {normalize(first.product)}:
        return first.product
    return f"{first.product} *({', '.join(inputs)})*"


def _distinct(inputs: Iterable[str]) -> list[str]:
    seen: dict[str, str] = {}
    for item in inputs:
        seen.setdefault(normalize(item), item)
    return list(seen.values())
