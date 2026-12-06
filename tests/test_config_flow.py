from homeassistant.data_entry_flow import FlowResultType
from shop import DOMAIN, LIST, add_entry, add_list, add_todo


async def start(hass):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})


async def configure(hass, result, user_input):
    return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


def fields(result) -> dict:
    return {str(key): key for key in result["data_schema"].schema}


def default_name(result) -> str:
    return next(key for key in result["data_schema"].schema if key == "name").default()


def todo_options(result) -> list[str]:
    selector = result["data_schema"].schema["todo_entity"]
    return [option["value"] for option in selector.config["options"]]


async def test_the_list_is_chosen_from_the_standard_lists_only(hass):
    add_todo(hass, "local_todo", "shopping_list")
    add_todo(hass, "local_todo", "chores")
    add_todo(hass, "someone_elses", "tasks")
    result = await start(hass)
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "user")
    assert todo_options(result) == ["todo.chores", LIST, "create_list"]


async def test_shipped_data_is_offered_only_in_a_language_that_has_some(hass):
    assert "shipped_data" not in fields(await start(hass))
    hass.config.language = "de-AT"
    assert "shipped_data" in fields(await start(hass))


async def test_creates_the_entry_with_the_chosen_settings(hass):
    hass.config.language = "de"
    add_todo(hass, "local_todo", "shopping_list")
    result = await configure(hass, await start(hass), {"todo_entity": LIST, "shipped_data": False})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert (result["title"], result["data"]) == ("Grocery Categorize", {})
    assert result["options"] == {"todo_entity": LIST, "shipped_data": False}
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert not entry.runtime_data.catalog.products


async def test_only_one_entry_is_allowed(hass):
    await add_entry(hass)
    result = await start(hass)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "single_instance_allowed")


async def test_the_options_change_the_threshold_and_apply_at_once(hass):
    add_todo(hass, "local_todo", "shopping_list")
    entry = await add_entry(hass)
    entry.runtime_data.catalog.save_product("Vollmilch", [], "fallback")
    await entry.runtime_data.async_catalog_changed()
    assert entry.runtime_data.classifier.classify(["Vollmilsch"])[0].product == "Vollmilch"

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert (flow["type"], flow["step_id"]) == (FlowResultType.FORM, "init")
    assert {"todo_entity", "threshold"} <= set(fields(flow))
    done = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"todo_entity": LIST, "threshold": 99.0}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["threshold"] == 99 and isinstance(entry.options["threshold"], int)
    assert entry.runtime_data.classifier.classify(["Vollmilsch"])[0].product is None


async def test_a_new_local_todo_list_can_be_created_from_the_flow(hass):
    result = await start(hass)
    assert todo_options(result) == ["create_list"]
    result = await configure(hass, result, {"todo_entity": "create_list"})
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "new_list")
    assert default_name(result) == "Shopping list"

    result = await configure(hass, result, {"name": "Weekly shop"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"]["todo_entity"] == "todo.weekly_shop"
    lists = hass.config_entries.async_entries("local_todo")
    assert [entry.title for entry in lists] == ["Weekly shop"]
    assert hass.states.get("todo.weekly_shop")


async def test_the_new_list_name_defaults_to_the_language(hass):
    hass.config.language = "de"
    result = await configure(hass, await start(hass), {"todo_entity": "create_list"})
    assert default_name(result) == "Einkaufsliste"


async def test_a_list_that_exists_cannot_be_created_again(hass):
    await add_list(hass, "Shopping list")
    result = await configure(hass, await start(hass), {"todo_entity": "create_list"})
    result = await configure(hass, result, {"name": "shopping list"})
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "new_list")
    assert result["errors"] == {"base": "list_exists"}

    result = await configure(hass, result, {"name": "Chores"})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_the_options_can_create_a_list_too(hass):
    entry = await add_entry(hass)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"todo_entity": "create_list", "threshold": 70}
    )
    assert flow["step_id"] == "new_list"
    done = await hass.config_entries.options.async_configure(flow["flow_id"], {"name": "Party"})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert (entry.options["todo_entity"], entry.options["threshold"]) == ("todo.party", 70)


async def test_the_shipped_data_option_stays_while_the_data_is_in_use(hass):
    hass.config.language = "de"
    add_todo(hass, "local_todo", "shopping_list")
    entry = await add_entry(hass, {"shipped_data": True})
    hass.config.language = "en"
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert "shipped_data" in fields(flow)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"todo_entity": LIST, "threshold": 80}
    )
    assert entry.options["shipped_data"] is True


async def test_an_option_the_form_did_not_show_is_kept(hass):
    add_todo(hass, "local_todo", "shopping_list")
    entry = await add_entry(hass, {"shipped_data": False})
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert "shipped_data" not in fields(flow)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"todo_entity": LIST, "threshold": 70}
    )
    assert entry.options["shipped_data"] is False and entry.options["threshold"] == 70
