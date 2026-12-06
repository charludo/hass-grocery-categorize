import pytest
from homeassistant.components import frontend
from homeassistant.config_entries import ConfigEntryState
from shop import PACKAGE, add_entry, add_list

URL_PATH = "grocery-categorize"


def panel(hass):
    return hass.data[frontend.DATA_PANELS].get(URL_PATH)


@pytest.mark.parametrize(
    ("language", "title"), [("en", "Grocery Categorize"), ("de", "Grocery Categorize")]
)
async def test_the_panel_is_registered_for_everyone(hass, language, title):
    hass.config.language = language
    await add_list(hass)
    await add_entry(hass)
    registered = panel(hass)
    assert registered.sidebar_title == title
    assert registered.sidebar_icon == "mdi:cart-variant"
    assert registered.require_admin is False
    custom = registered.config["_panel_custom"]
    assert custom["name"] == "grocery-categorize-panel"
    assert custom["module_url"] == "/grocery_categorize/grocery-categorize-panel.js?v=0.1.0"


async def test_the_panel_module_is_served_once(hass):
    await add_list(hass)
    entry = await add_entry(hass)
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    paths = [
        resource.canonical
        for resource in hass.http.app.router.resources()
        if "grocery" in resource.canonical
    ]
    assert paths == ["/grocery_categorize/grocery-categorize-panel.js"]
    assert (PACKAGE / "frontend" / "grocery-categorize-panel.js").is_file()


async def test_the_panel_goes_with_the_entry(hass):
    await add_list(hass)
    entry = await add_entry(hass)
    assert panel(hass)
    await hass.config_entries.async_unload(entry.entry_id)
    assert panel(hass) is None
    await hass.config_entries.async_setup(entry.entry_id)
    assert panel(hass)
