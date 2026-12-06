from __future__ import annotations

from functools import partial

import voluptuous as vol
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.helpers import config_validation as cv

from .const import ATTR_STORE, DOMAIN
from .coordinator import loaded_coordinator

RENDER_SCHEMA = vol.Schema({vol.Required(ATTR_STORE): vol.All(cv.string, vol.Length(min=1))})


async def _render(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    return await loaded_coordinator(hass).async_render(call.data[ATTR_STORE])


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    hass.services.async_register(
        DOMAIN,
        "render",
        partial(_render, hass),
        schema=RENDER_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
