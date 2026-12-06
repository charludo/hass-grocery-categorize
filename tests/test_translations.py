import json

import pytest
from homeassistant.helpers.translation import async_get_translations
from shop import DOMAIN, PACKAGE, add_entry


def keys(node, prefix=""):
    if not isinstance(node, dict):
        return {prefix}
    return {key for name, child in node.items() for key in keys(child, f"{prefix}.{name}")}


def test_german_has_every_text_english_has():
    english = json.loads((PACKAGE / "strings.json").read_text())
    german = json.loads((PACKAGE / "translations" / "de.json").read_text())
    assert keys(german) == keys(english)


@pytest.mark.parametrize("language", ["en", "de"])
async def test_the_markdown_texts_and_errors_load(hass, language):
    await add_entry(hass)
    texts = await async_get_translations(hass, language, "selector", [DOMAIN])
    assert {key.rsplit(".", 1)[1] for key in texts} == set(
        json.loads((PACKAGE / "strings.json").read_text())["selector"]["texts"]["options"]
    )
    exceptions = await async_get_translations(hass, language, "exceptions", [DOMAIN])
    assert {key.split(".")[3] for key in exceptions} == {
        "unknown_store",
        "todo_unavailable",
        "not_loaded",
        "unsupported_todo",
        "duplicate_form",
        "duplicate_name",
        "empty_name",
        "fallback_section",
        "no_products",
        "unknown_section",
        "unknown_product",
        "yaml_store",
    }


@pytest.mark.parametrize(("language", "name"), [("en", "Shopping list"), ("de", "Einkaufsliste")])
async def test_the_entity_name_loads(hass, language, name):
    await add_entry(hass)
    translations = await async_get_translations(hass, language, "entity", [DOMAIN])
    assert translations[f"component.{DOMAIN}.entity.sensor.shopping_list.name"] == name


@pytest.mark.parametrize("language", ["en", "de"])
async def test_the_issue_texts_load(hass, language):
    await add_entry(hass)
    issues = await async_get_translations(hass, language, "issues", [DOMAIN])
    assert {key.split(".")[3] for key in issues} == {"yaml_unknown_section", "duplicate_store"}


@pytest.mark.parametrize(
    ("language", "message"),
    [
        ("en", '"frischer kurkuma" is already a name of the product "Kurkuma frisch".'),
        ("de", "„frischer kurkuma“ ist bereits eine Bezeichnung des Produkts „Kurkuma frisch“."),
    ],
)
async def test_the_duplicate_form_message_quotes_the_product(hass, language, message):
    await add_entry(hass)
    texts = await async_get_translations(hass, language, "exceptions", [DOMAIN])
    template = texts[f"component.{DOMAIN}.exceptions.duplicate_form.message"]
    assert template.format(form="frischer kurkuma", product="Kurkuma frisch") == message
