"""The core must not import Home Assistant: it is loaded under a stand-in package,
so the real `__init__` (which does) never runs. The Home Assistant tests hand the
same modules to the integration as its `core`, so there is one copy of the core,
under one name."""

import importlib
import pkgutil
import sys
import types
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "custom_components" / "grocery_categorize"

package = types.ModuleType("grocery_categorize")
package.__path__ = [str(PACKAGE)]
sys.modules.setdefault("grocery_categorize", package)


def share_core(integration: str) -> None:
    core = importlib.import_module("grocery_categorize.core")
    sys.modules[f"{integration}.core"] = core
    for module in pkgutil.iter_modules(core.__path__):
        name = f"core.{module.name}"
        sys.modules[f"{integration}.{name}"] = importlib.import_module(f"grocery_categorize.{name}")
