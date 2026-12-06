from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN

YAML_UNKNOWN_SECTION = "yaml_unknown_section"
DUPLICATE_STORE = "duplicate_store"


@dataclass(frozen=True, slots=True)
class Issue:
    key: str
    placeholders: dict[str, str]


def async_sync_issues(hass: HomeAssistant, wanted: Mapping[str, Issue]) -> None:
    for issue_id in async_issue_ids(hass) - wanted.keys():
        ir.async_delete_issue(hass, DOMAIN, issue_id)
    for issue_id, issue in wanted.items():
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=issue.key,
            translation_placeholders=issue.placeholders,
        )


def async_issue_ids(hass: HomeAssistant) -> set[str]:
    return {issue_id for domain, issue_id in ir.async_get(hass).issues if domain == DOMAIN}
