import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from shop import DOMAIN, add_entry, add_list, add_store, render, section_id

ITEMS = ["Apfel", "Milch", "Bananen", "Xylophon"]
REWE = ("REWE", ["Obst", "Milchprodukte", "Sonstiges"])


def today() -> str:
    return dt_util.now().date().isoformat()


async def german(hass, stores=(), items=()):
    hass.config.language = "de"
    await add_list(hass, items=items)
    entry = await add_entry(hass, {"shipped_data": True})
    for name, sections in stores:
        add_store(entry.runtime_data, name, sections)
    return entry


async def test_renders_a_list_for_a_store(hass):
    entry = await german(hass, [REWE], ITEMS)
    result = await render(hass, "REWE")
    assert result["store"] == "REWE" and result["count"] == 4
    assert result["generated_at"] == entry.runtime_data.data.generated_at.isoformat()
    assert (
        result["markdown"]
        == (
            f"*{today()}*  \n*REWE*  \n<br/>\n"
            "### Obst\nApfel  \nBanane *(Bananen)*  \n<br/>\n"
            "### Milchprodukte\nMilch  \n<br/>\n"
            "### Sonstiges\nXylophon  \n<br/>"
        )
        + "\n"
    )


async def test_the_store_name_ignores_case(hass):
    await german(hass, [REWE], ITEMS)
    assert (await render(hass, " rewe "))["store"] == "REWE"


async def test_an_item_the_store_lacks_is_named_in_the_hint(hass):
    await german(hass, [("Markt", ["Obst"])], ["Apfel", "Aspirin"])
    markdown = (await render(hass, "Markt"))["markdown"]
    assert markdown.endswith("*(Nicht in Markt: Apotheke)*\n")


async def test_only_open_items_are_rendered(hass):
    entry = await german(hass, [REWE])
    entity_id = await add_list(hass, "Other list", ["Apfel", "Milch"])
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "todo_entity": entity_id}
    )
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": entity_id, "item": "Milch", "status": "completed"},
        blocking=True,
    )
    markdown = (await render(hass, "REWE"))["markdown"]
    assert "Apfel" in markdown and "Milch" not in markdown


async def test_an_empty_list_renders_the_header_and_the_note(hass):
    await german(hass, [REWE])
    result = await render(hass, "REWE")
    assert result["count"] == 0
    assert result["markdown"] == f"*{today()}*  \n*REWE*  \n<br/>\n_Keine Einträge._\n"


async def test_the_texts_follow_the_language(hass):
    await add_list(hass)
    entry = await add_entry(hass)
    add_store(entry.runtime_data, "A", [])
    assert (await render(hass, "A"))["markdown"].endswith("_No items._\n")


async def test_an_unknown_store_names_the_known_ones(hass):
    await add_list(hass)
    entry = await add_entry(hass)
    add_store(entry.runtime_data, "A", [])
    add_store(entry.runtime_data, "B", [])
    with pytest.raises(ServiceValidationError) as error:
        await render(hass, "C")
    assert error.value.translation_key == "unknown_store"
    assert error.value.translation_placeholders == {"store": "C", "stores": "A, B"}


async def test_a_missing_list_is_an_error_and_keeps_the_last_result(hass):
    await add_list(hass, items=["Apfel"])
    entry = await add_entry(hass)
    add_store(entry.runtime_data, "A", [])
    first = await render(hass, "A")
    await hass.config_entries.async_remove(
        hass.config_entries.async_entries("local_todo")[0].entry_id
    )
    with pytest.raises(HomeAssistantError) as error:
        await render(hass, "A")
    assert error.value.translation_key == "todo_unavailable"
    assert entry.runtime_data.data.generated_at.isoformat() == first["generated_at"]


async def test_rendering_without_an_entry_is_an_error(hass):
    assert await async_setup_component(hass, DOMAIN, {})
    with pytest.raises(ServiceValidationError) as error:
        await render(hass, "A")
    assert error.value.translation_key == "not_loaded"


async def test_a_catalog_edit_renders_the_last_store_again(hass):
    entry = await german(hass, [("A", ["Obst"])], ["Apfel"])
    coordinator = entry.runtime_data
    assert "Apfel" in (await render(hass, "A"))["markdown"]
    coordinator.catalog.save_product(
        "Apfel", ["boskop"], section_id(coordinator, "Gemüse"), previous_key="Apfel"
    )
    await coordinator.async_catalog_changed()
    assert "Apfel" not in coordinator.data.markdown
    assert coordinator.data.markdown.endswith("*(Nicht in A: Gemüse)*\n")


async def test_the_last_list_survives_a_restart(hass):
    entry = await german(hass, [REWE], ["Apfel"])
    last = await render(hass, "REWE")

    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.data.as_response() == last


async def test_a_yaml_store_renders_and_its_section_names_ignore_case(hass):
    hass.config.language = "de"
    await add_list(hass, items=["Apfel", "Xylophon"])
    await add_entry(
        hass,
        {"shipped_data": True},
        yaml={"stores": [{"name": "REWE", "sections": ["obst", "SONSTIGES", "Nowhere"]}]},
    )
    markdown = (await render(hass, "rewe"))["markdown"]
    assert "### Obst\nApfel  \n" in markdown and "### Sonstiges\nXylophon  \n" in markdown


async def test_a_ui_store_named_like_a_yaml_store_loses(hass):
    await add_list(hass, items=["Xylophon"])
    entry = await add_entry(hass, yaml={"stores": [{"name": "A", "sections": ["Other"]}]})
    add_store(entry.runtime_data, "a", [])
    assert "Xylophon" in (await render(hass, "A"))["markdown"]
    assert [store.name for store in entry.runtime_data.stores()] == ["A"]
