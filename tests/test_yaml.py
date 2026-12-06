import pytest
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
from shop import DOMAIN, LIST, add_entry, add_list, add_todo, module, render

YAML = {"todo_entity": LIST, "threshold": 90, "shipped_data": False}


async def test_yaml_with_a_list_creates_the_entry(hass):
    await add_list(hass)
    assert await async_setup_component(hass, DOMAIN, {DOMAIN: YAML})
    await hass.async_block_till_done()
    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.options == {"todo_entity": LIST, "threshold": 90, "shipped_data": False}


async def test_yaml_overwrites_the_options_at_every_start(hass):
    assert await async_setup_component(hass, DOMAIN, {DOMAIN: {"threshold": 95}})
    entry = await add_entry(hass, {"threshold": 60})
    assert entry.options["threshold"] == 95
    assert entry.options["todo_entity"] == LIST


async def test_the_options_flow_is_closed_while_yaml_sets_the_settings(hass):
    await add_list(hass)
    assert await async_setup_component(hass, DOMAIN, {DOMAIN: {"todo_entity": LIST}})
    await hass.async_block_till_done()
    [entry] = hass.config_entries.async_entries(DOMAIN)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert (flow["type"], flow["reason"]) == (FlowResultType.ABORT, "managed_in_yaml")


async def test_a_yaml_list_of_another_integration_fails_the_setup(hass):
    add_todo(hass, "someone_elses", "tasks")
    assert await async_setup_component(hass, DOMAIN, {DOMAIN: {"todo_entity": "todo.tasks"}})
    await hass.async_block_till_done()
    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert entry.state is ConfigEntryState.SETUP_ERROR


@pytest.mark.parametrize("conf", [{"threshold": 40}, {"todo_entity": "sensor.not_a_list"}])
async def test_invalid_yaml_is_rejected(hass, conf):
    yaml_config = await hass.async_add_executor_job(module, "yaml_config")
    with pytest.raises(vol.Invalid):
        yaml_config.CONFIG_SCHEMA({DOMAIN: conf})


@pytest.mark.parametrize(
    "conf",
    [
        {"stores": [{"name": "A", "sections": []}, {"name": "a", "sections": []}]},
        {"stores": [{"sections": []}]},
    ],
)
async def test_invalid_yaml_stores_are_rejected(hass, conf):
    yaml_config = await hass.async_add_executor_job(module, "yaml_config")
    with pytest.raises(vol.Invalid):
        yaml_config.CONFIG_SCHEMA({DOMAIN: conf})


async def test_yaml_store_defaults(hass):
    yaml_config = await hass.async_add_executor_job(module, "yaml_config")
    conf = yaml_config.CONFIG_SCHEMA({DOMAIN: {"stores": [{"name": "A", "sections": "Obst"}]}})
    [store] = yaml_config.YamlConfig.from_config(conf[DOMAIN]).stores
    assert (store.icon, store.color, store.sections) == ("mdi:cart-outline", None, ["Obst"])


async def test_yaml_stores_work_for_an_entry_made_in_the_ui(hass):
    await add_list(hass, items=["Xylophon"])
    await add_entry(hass, yaml={"stores": [{"name": "REWE", "sections": ["Other"]}]})
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert "Xylophon" in (await render(hass, "REWE"))["markdown"]
