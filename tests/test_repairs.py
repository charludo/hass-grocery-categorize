from homeassistant.helpers import issue_registry as ir
from shop import DOMAIN, add_entry, add_list, render


def issues(hass) -> dict[str, tuple]:
    return {
        issue.translation_key: (issue.translation_placeholders, issue.is_fixable)
        for (domain, _), issue in ir.async_get(hass).issues.items()
        if domain == DOMAIN
    }


async def test_a_yaml_store_with_an_unknown_section_raises_an_issue_and_renders_without_it(hass):
    await add_list(hass, items=["Xylophon"])
    entry = await add_entry(
        hass, yaml={"stores": [{"name": "A", "sections": ["Other", "Fish", "Meat"]}]}
    )
    assert issues(hass) == {
        "yaml_unknown_section": ({"store": "A", "sections": "Fish, Meat"}, False)
    }
    assert "Xylophon" in (await render(hass, "A"))["markdown"]

    entry.runtime_data.catalog.add_section("Fish")
    await entry.runtime_data.async_catalog_changed()
    assert issues(hass) == {"yaml_unknown_section": ({"store": "A", "sections": "Meat"}, False)}

    entry.runtime_data.catalog.add_section("Meat")
    await entry.runtime_data.async_catalog_changed()
    assert issues(hass) == {}


async def test_a_ui_store_named_like_a_yaml_store_raises_an_issue_and_loses(hass):
    await add_list(hass, items=["Xylophon"])
    entry = await add_entry(hass, yaml={"stores": [{"name": "A", "sections": ["Other"]}]})
    catalog = entry.runtime_data.catalog
    catalog.save_store("a", [])
    await entry.runtime_data.async_catalog_changed()
    assert issues(hass) == {"duplicate_store": ({"store": "a"}, False)}
    assert "Xylophon" in (await render(hass, "A"))["markdown"]

    catalog.delete_store(catalog.stores[0].id)
    await entry.runtime_data.async_catalog_changed()
    assert issues(hass) == {}


async def test_unloading_clears_the_issues(hass):
    entry = await add_entry(hass, yaml={"stores": [{"name": "A", "sections": ["Fish"]}]})
    assert issues(hass)
    await hass.config_entries.async_unload(entry.entry_id)
    assert issues(hass) == {}
