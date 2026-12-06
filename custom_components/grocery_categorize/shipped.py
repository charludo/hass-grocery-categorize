from __future__ import annotations

from pathlib import Path

from homeassistant.core import HomeAssistant

from .core.seed import ShippedData

DATA_DIR = Path(__file__).parent / "data"
LANGUAGES = frozenset(path.stem for path in DATA_DIR.glob("*.json"))


def language_with_data(hass: HomeAssistant) -> str | None:
    language = hass.config.language.split("-")[0]
    return language if language in LANGUAGES else None


def load(language: str) -> ShippedData:
    return ShippedData.load(DATA_DIR / f"{language}.json")
