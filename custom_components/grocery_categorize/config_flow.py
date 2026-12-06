from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    SOURCE_USER,
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_SHIPPED_DATA,
    CONF_THRESHOLD,
    CONF_TODO_ENTITY,
    CREATE_LIST,
    DEFAULT_SHIPPED_DATA,
    DOMAIN,
    LOCAL_TODO,
    MAX_THRESHOLD,
    MIN_THRESHOLD,
    SUPPORTED_TODO_PLATFORMS,
    TITLE,
)
from .core.classifier import DEFAULT_THRESHOLD
from .shipped import language_with_data
from .texts import async_texts
from .yaml_config import DATA_YAML

LOCAL_TODO_LIST_NAME = "todo_list_name"


def _todo_options(hass: HomeAssistant) -> list[SelectOptionDict]:
    options = []
    for entry in er.async_get(hass).entities.values():
        if entry.domain != "todo" or entry.platform not in SUPPORTED_TODO_PLATFORMS:
            continue
        if entry.disabled:
            continue
        state = hass.states.get(entry.entity_id)
        label = state.name if state else entry.name or entry.original_name or entry.entity_id
        options.append(SelectOptionDict(value=entry.entity_id, label=label))
    return sorted(options, key=lambda option: option["label"].casefold())


async def _create_list(hass: HomeAssistant, name: str) -> tuple[str | None, str | None]:
    result = await hass.config_entries.flow.async_init(
        LOCAL_TODO, context={"source": SOURCE_USER}, data={LOCAL_TODO_LIST_NAME: name}
    )
    if result["type"] is not FlowResultType.CREATE_ENTRY:
        return None, "list_exists"
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, result["result"].entry_id):
        if entity.domain == "todo":
            return entity.entity_id, None
    return None, "list_failed"


class _ListChoice(ABC):
    hass: HomeAssistant

    def __init__(self) -> None:
        super().__init__()
        self._settings: dict[str, Any] = {}

    @abstractmethod
    def _finish(self, settings: dict[str, Any]) -> ConfigFlowResult: ...

    async def _async_choose(
        self,
        step_id: str,
        user_input: dict[str, Any] | None,
        current: Mapping[str, Any],
        *,
        with_threshold: bool,
        with_shipped: bool,
    ) -> ConfigFlowResult:
        if user_input is None:
            texts = await async_texts(self.hass)
            options = [
                *_todo_options(self.hass),
                SelectOptionDict(value=CREATE_LIST, label=texts["create_list"]),
            ]
            schema: dict[Any, Any] = {
                vol.Required(
                    CONF_TODO_ENTITY, default=current.get(CONF_TODO_ENTITY, vol.UNDEFINED)
                ): SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                )
            }
            if with_threshold:
                schema[
                    vol.Required(
                        CONF_THRESHOLD, default=current.get(CONF_THRESHOLD, DEFAULT_THRESHOLD)
                    )
                ] = NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_THRESHOLD, max=MAX_THRESHOLD, step=1, mode=NumberSelectorMode.SLIDER
                    )
                )
            if with_shipped:
                schema[
                    vol.Required(
                        CONF_SHIPPED_DATA,
                        default=current.get(CONF_SHIPPED_DATA, DEFAULT_SHIPPED_DATA),
                    )
                ] = BooleanSelector()
            return self.async_show_form(step_id=step_id, data_schema=vol.Schema(schema))
        if CONF_THRESHOLD in user_input:
            user_input[CONF_THRESHOLD] = int(user_input[CONF_THRESHOLD])
        if user_input[CONF_TODO_ENTITY] == CREATE_LIST:
            self._settings = user_input
            return await self.async_step_new_list()
        return self._finish(user_input)

    async def async_step_new_list(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            entity_id, error = await _create_list(self.hass, user_input[CONF_NAME])
            if entity_id:
                return self._finish({**self._settings, CONF_TODO_ENTITY: entity_id})
            errors["base"] = error
        texts = await async_texts(self.hass)
        return self.async_show_form(
            step_id="new_list",
            data_schema=vol.Schema(
                {vol.Required(CONF_NAME, default=texts["default_list_name"]): TextSelector()}
            ),
            errors=errors,
        )


class GroceryCategorizeConfigFlow(_ListChoice, ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return GroceryCategorizeOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_choose(
            "user",
            user_input,
            {},
            with_threshold=False,
            with_shipped=bool(language_with_data(self.hass)),
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        return self._finish(import_data)

    def _finish(self, settings: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(title=TITLE, data={}, options=settings)


class GroceryCategorizeOptionsFlow(_ListChoice, OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self.hass.data[DATA_YAML].settings:
            return self.async_abort(reason="managed_in_yaml")
        return await self._async_choose(
            "init",
            user_input,
            self.config_entry.options,
            with_threshold=True,
            with_shipped=self._has_shipped_data(),
        )

    def _finish(self, settings: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(data={**self.config_entry.options, **settings})

    def _has_shipped_data(self) -> bool:
        entry = self.config_entry
        seeded = entry.state is ConfigEntryState.LOADED and entry.runtime_data.snapshot
        return bool(language_with_data(self.hass) or seeded)
