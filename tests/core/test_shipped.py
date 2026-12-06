from grocery_categorize.core.catalog import FALLBACK_ID, Catalog
from grocery_categorize.core.classifier import Classifier


def test_shipped_data_is_a_valid_catalog(shipped, de_catalog):
    Catalog.from_dict(de_catalog.to_dict())
    assert shipped.version == 2
    assert de_catalog.section(FALLBACK_ID).name == shipped.fallback


def test_decided_duplicates_live_in_one_place(de_catalog):
    sections = {section.id: section.name for section in de_catalog.sections}
    where = {p.key: sections[p.section] for p in de_catalog.products}
    assert where["Matjes"] == "Konserven"
    assert where["Sojasoße"] == where["Sriracha"] == "Asia"
    assert "soja sauce" in de_catalog.product("Sojasoße").aliases
    assert "sriracha asia" in de_catalog.product("Sriracha").aliases


def test_tomaten_are_produce_not_sauce(de_catalog):
    sections = {section.id: section.name for section in de_catalog.sections}
    matches = Classifier(de_catalog).classify(
        ["Tomaten", "Tomate", "Gehackte Tomaten", "Tomatensoße"]
    )
    assert {m.item: sections[m.section] for m in matches} == {
        "Tomaten": "Gemüse",
        "Tomate": "Gemüse",
        "Gehackte Tomaten": "Tomatensoße",
        "Tomatensoße": "Tomatensoße",
    }


def test_only_three_sections_combine_two_topics_with_an_ampersand(shipped):
    assert {s.name for s in shipped.sections if "&" in s.name} == {
        "Salz & Gewürze",
        "Seife & Shampoo",
        "Kaffee & Tee",
    }


def test_juices_and_cereals_have_their_own_sections(de_catalog):
    sections = {section.id: section.name for section in de_catalog.sections}
    where = {p.key: sections[p.section] for p in de_catalog.products}
    for juice in ("Orangensaft", "Apfelsaft", "Multivitaminsaft", "Zitronensaft"):
        assert where[juice] == "Fruchtsäfte"
    for cereal in ("Haferflocken", "Müsli", "Cornflakes", "Porridge"):
        assert where[cereal] == "Cerealien"
    assert where["Cola"] == where["Schorle"] == "Softdrinks"
    assert where["Olivenöl"] == "Öl" and where["Balsamico"] == "Essig"
    assert where["Spaghetti"] == "Nudeln" and where["Basmatireis"] == "Reis"
    assert where["Müllbeutel"] == "Müll" and where["Spülmittel"] == "Reinigungsmittel"
    assert where["Blumenerde"] == "Gartencenter" and where["Schraube"] == "Baumarkt"
