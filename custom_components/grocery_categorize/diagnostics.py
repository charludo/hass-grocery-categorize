from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import GroceryConfigEntry
from .issues import async_issue_ids
from .yaml_config import DATA_YAML


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: GroceryConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    catalog = coordinator.catalog
    yaml = hass.data[DATA_YAML]
    last = coordinator.data
    return {
        "options": dict(entry.options),
        "yaml": {"settings": sorted(yaml.settings), "stores": len(yaml.stores)},
        "counts": {
            "sections": len(catalog.sections),
            "products": len(catalog.products),
            "forms": sum(len(product.forms) for product in catalog.products),
            "stores": len(catalog.stores),
        },
        "shipped": (
            {"language": snapshot.language, "version": snapshot.version}
            if (snapshot := coordinator.snapshot)
            else None
        ),
        "last": (
            {
                "store": last.store,
                "generated_at": last.generated_at.isoformat(),
                "count": last.count,
                "unknown": len(last.unknown),
            }
            if last
            else None
        ),
        "issues": sorted(async_issue_ids(hass)),
    }
