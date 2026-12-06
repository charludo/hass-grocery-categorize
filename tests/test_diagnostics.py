from shop import LIST, add_entry, add_list, module, render


async def test_diagnostics_describe_the_setup_without_item_texts(hass):
    hass.config.language = "de"
    await add_list(hass, items=["Geheimes Zeug", "Apfel"])
    entry = await add_entry(
        hass,
        {"shipped_data": True},
        yaml={"stores": [{"name": "A", "sections": ["Obst", "Nowhere"]}], "threshold": 80},
    )
    await render(hass, "A")
    diagnostics_module = await hass.async_add_executor_job(module, "diagnostics")
    diagnostics = await diagnostics_module.async_get_config_entry_diagnostics(hass, entry)
    catalog = entry.runtime_data.catalog

    assert diagnostics["options"] == {"todo_entity": LIST, "shipped_data": True, "threshold": 80}
    assert diagnostics["yaml"] == {"settings": ["threshold"], "stores": 1}
    assert diagnostics["counts"] == {
        "sections": len(catalog.sections),
        "products": len(catalog.products),
        "forms": sum(len(p.forms) for p in catalog.products),
        "stores": 0,
    }
    assert diagnostics["shipped"] == {"language": "de", "version": 2}
    assert diagnostics["last"]["store"] == "A" and diagnostics["last"]["unknown"] == 1
    assert diagnostics["issues"] == ["yaml_unknown_section_yaml:a"]
    assert "Geheimes" not in str(diagnostics)
