from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from rapidfuzz import fuzz, process

from .normalize import normalize

if TYPE_CHECKING:
    from .catalog import Catalog

DEFAULT_THRESHOLD = 80
CLOSE_CALL_MARGIN = 10


@dataclass(frozen=True, slots=True)
class Match:
    item: str
    product: str | None
    section: str | None
    score: float


class Classifier:
    def __init__(self, catalog: Catalog, threshold: float = DEFAULT_THRESHOLD) -> None:
        self._threshold = threshold
        section_order = {section.id: index for index, section in enumerate(catalog.sections)}
        products = sorted(catalog.products, key=lambda product: section_order[product.section])
        self._products = [(product.key, product.section) for product in products]
        self._forms: list[str] = []
        self._exact: dict[str, str] = {}
        self._owner: list[int] = []
        for index, product in enumerate(products):
            for form in (product.key, *product.aliases):
                self._forms.append(normalize(form))
                self._exact[self._forms[-1]] = product.key
                self._owner.append(index)
        self._squashed = [form.replace(" ", "") for form in self._forms]

    def classify(self, items: Iterable[str]) -> list[Match]:
        matches = []
        for item in (item.strip() for item in items):
            if not item:
                continue
            ranked = self.candidates(item, 1)
            if not ranked:
                matches.append(Match(item, None, None, 0.0))
            elif ranked[0].score >= self._threshold:
                matches.append(ranked[0])
            else:
                matches.append(Match(item, None, None, ranked[0].score))
        return matches

    def is_exact(self, item: str, product: str) -> bool:
        return self._exact.get(normalize(item)) == product

    def is_close_call(self, match: Match) -> bool:
        return (
            match.product is not None
            and match.score < self._threshold + CLOSE_CALL_MARGIN
            and not self.is_exact(match.item, match.product)
        )

    def candidates(self, item: str, count: int) -> list[Match]:
        normalized = normalize(item)
        token_scores = process.extract_iter(normalized, self._forms, scorer=fuzz.token_set_ratio)
        squashed_scores = process.extract_iter(
            normalized.replace(" ", ""), self._squashed, scorer=fuzz.ratio
        )
        best: dict[int, float] = {}
        for (_, token, index), (_, squashed, _) in zip(token_scores, squashed_scores, strict=True):
            owner = self._owner[index]
            best[owner] = max(best.get(owner, 0.0), token, squashed)

        def rank(owner: int) -> tuple[float, int, int]:
            key_distance = abs(len(self._products[owner][0]) - len(normalized))
            return (-best[owner], key_distance, owner)

        return [
            Match(item, *self._products[owner], best[owner])
            for owner in sorted(best, key=rank)[:count]
        ]
