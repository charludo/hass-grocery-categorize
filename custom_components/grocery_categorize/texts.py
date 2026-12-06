from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN

PREFIX = f"component.{DOMAIN}.selector.texts.options."


async def async_texts(hass: HomeAssistant) -> dict[str, str]:
    translations = await async_get_translations(hass, hass.config.language, "selector", [DOMAIN])
    return {key.removeprefix(PREFIX): text for key, text in translations.items()}
