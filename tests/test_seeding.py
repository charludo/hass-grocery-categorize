import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from shop import add_entry, section_id


async def german(hass, options=None, **kwargs):
    hass.config.language = "de"
    return await add_entry(hass, {"shipped_data": True, **(options or {})}, **kwargs)


async def test_seeds_the_shipped_data_of_the_language(hass):
    entry = await german(hass)
    catalog = entry.runtime_data.catalog
    assert catalog.section("fallback").name == "Sonstiges"
    assert catalog.section_named("Obst") and catalog.product("Apfel")
    assert entry.runtime_data.snapshot.language == "de"


async def test_a_language_without_data_starts_with_only_the_fallback_section(hass):
    entry = await add_entry(hass, {"shipped_data": True})
    catalog = entry.runtime_data.catalog
    assert [s.name for s in catalog.sections] == ["Other"] and not catalog.products
    assert entry.runtime_data.snapshot is None


async def test_the_shipped_data_stays_out_when_switched_off(hass):
    hass.config.language = "de"
    entry = await add_entry(hass)
    assert not entry.runtime_data.catalog.products


async def test_a_new_data_version_merges_without_touching_edits(hass):
    entry = await german(hass)
    coordinator = entry.runtime_data
    coordinator.catalog.save_product(
        "Apfel", ["boskop", "my apple"], section_id(coordinator, "Obst"), previous_key="Apfel"
    )
    coordinator.catalog.delete_product("Banane")
    coordinator.snapshot = type(coordinator.snapshot)(
        "de", 0, coordinator.snapshot.sections, coordinator.snapshot.products
    )
    await hass.config_entries.async_reload(entry.entry_id)
    coordinator = entry.runtime_data
    assert coordinator.snapshot.version == 2
    assert coordinator.catalog.product("Apfel").aliases == ["boskop", "my apple"]
    with pytest.raises(Exception, match="Banane"):
        coordinator.catalog.product("Banane")


async def test_the_catalog_survives_a_restart(hass):
    entry = await german(hass)
    coordinator = entry.runtime_data
    coordinator.catalog.save_product("Zitronat", [], section_id(coordinator, "Obst"))

    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.catalog.product("Zitronat")


async def test_a_list_of_another_integration_is_not_supported(hass):
    er.async_get(hass).async_get_or_create(
        "todo", "someone_elses", "tasks", suggested_object_id="tasks"
    )
    entry = await add_entry(hass, {"todo_entity": "todo.tasks"}, loaded=False)
    assert entry.state is ConfigEntryState.SETUP_ERROR


async def test_turning_the_shipped_data_on_merges_it_at_once(hass):
    hass.config.language = "de"
    entry = await add_entry(hass)
    hass.config_entries.async_update_entry(entry, options={**entry.options, "shipped_data": True})
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert coordinator.catalog.product("Apfel") and coordinator.snapshot.language == "de"
