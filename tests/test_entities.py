from homeassistant.helpers import entity_registry as er
from shop import add_entry, add_list, render

SENSOR = "sensor.grocery_categorize_shopping_list"


async def test_the_sensor_is_unknown_before_the_first_render(hass):
    await add_list(hass)
    await add_entry(hass)
    state = hass.states.get(SENSOR)
    assert state.state == "unknown"
    assert "markdown" not in state.attributes


async def test_the_sensor_follows_each_render(hass):
    await add_list(hass, items=["Apfel", "Xylophon"])
    await add_entry(hass, yaml={"stores": [{"name": "A", "sections": ["Other"]}]})
    result = await render(hass, "A")
    await hass.async_block_till_done()
    state = hass.states.get(SENSOR)
    assert state.state == str(result["count"]) == "2"
    assert (
        state.attributes.items()
        >= {
            "store": "A",
            "generated_at": result["generated_at"],
            "markdown": result["markdown"],
        }.items()
    )


async def test_the_sensor_belongs_to_a_service_device(hass):
    entry = await add_entry(hass)
    entity = er.async_get(hass).async_get(SENSOR)
    assert entity.unique_id == f"{entry.entry_id}_shopping_list"
    assert entity.translation_key == "shopping_list"
