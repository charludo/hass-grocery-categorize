from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN, PANEL_COMPONENT, PANEL_ICON, PANEL_URL_PATH
from .texts import async_texts

MODULE_URL = f"/{DOMAIN}/{PANEL_COMPONENT}.js"
MODULE_PATH = Path(__file__).parent / "frontend" / f"{PANEL_COMPONENT}.js"


async def async_register_static_path(hass: HomeAssistant) -> None:
    await hass.http.async_register_static_paths(
        [StaticPathConfig(MODULE_URL, str(MODULE_PATH), cache_headers=False)]
    )


async def async_register_panel(hass: HomeAssistant) -> None:
    integration = await async_get_integration(hass, DOMAIN)
    texts = await async_texts(hass)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_COMPONENT,
        sidebar_title=texts["panel_title"],
        sidebar_icon=PANEL_ICON,
        module_url=f"{MODULE_URL}?v={integration.version}",
        embed_iframe=False,
        require_admin=False,
    )


def async_remove_panel(hass: HomeAssistant) -> None:
    frontend.async_remove_panel(hass, PANEL_URL_PATH)
