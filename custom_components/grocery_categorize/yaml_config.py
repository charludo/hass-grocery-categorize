from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import voluptuous as vol
from homeassistant.const import CONF_ICON, CONF_NAME
from homeassistant.helpers import config_validation as cv
from homeassistant.util.hass_dict import HassKey

from .const import (
    CONF_COLOR,
    CONF_SECTIONS,
    CONF_SHIPPED_DATA,
    CONF_STORES,
    CONF_THRESHOLD,
    CONF_TODO_ENTITY,
    DOMAIN,
    MAX_THRESHOLD,
    MIN_THRESHOLD,
)
from .core.catalog import DEFAULT_ICON, name_key

SETTINGS = (CONF_TODO_ENTITY, CONF_THRESHOLD, CONF_SHIPPED_DATA)


def _distinct_names(stores: list[dict[str, Any]]) -> list[dict[str, Any]]:
    names = [name_key(store[CONF_NAME]) for store in stores]
    if len(set(names)) != len(names):
        raise vol.Invalid("more than one store has the same name")
    return stores


STORE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): vol.All(cv.string, vol.Length(min=1)),
        vol.Optional(CONF_ICON, default=DEFAULT_ICON): cv.icon,
        vol.Optional(CONF_COLOR): cv.string,
        vol.Required(CONF_SECTIONS): vol.All(cv.ensure_list, [cv.string]),
    }
)

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Optional(CONF_TODO_ENTITY): cv.entity_domain("todo"),
                vol.Optional(CONF_THRESHOLD): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_THRESHOLD, max=MAX_THRESHOLD)
                ),
                vol.Optional(CONF_SHIPPED_DATA): cv.boolean,
                vol.Optional(CONF_STORES, default=[]): vol.All([STORE_SCHEMA], _distinct_names),
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)


@dataclass(frozen=True, slots=True)
class YamlStore:
    name: str
    icon: str
    color: str | None
    sections: list[str]


@dataclass(frozen=True, slots=True)
class YamlConfig:
    settings: dict[str, Any] = field(default_factory=dict)
    stores: list[YamlStore] = field(default_factory=list)

    @classmethod
    def from_config(cls, conf: dict[str, Any]) -> YamlConfig:
        return cls(
            {key: conf[key] for key in SETTINGS if key in conf},
            [
                YamlStore(
                    store[CONF_NAME],
                    store[CONF_ICON],
                    store.get(CONF_COLOR),
                    store[CONF_SECTIONS],
                )
                for store in conf.get(CONF_STORES, [])
            ],
        )


DATA_YAML: HassKey[YamlConfig] = HassKey(DOMAIN)
