"""The prototype's rendering of a fixed list at four stores (.agents/step2/prototype_listing.py),
shown unchanged by the rebuild: the German data, the prototype's hint text and today's date."""

from datetime import date

import pytest

from grocery_categorize.core.catalog import Store
from grocery_categorize.core.classifier import Classifier
from grocery_categorize.core.listing import ListingTexts, render

TEXTS = ListingTexts(no_items="_Keine Einträge._", not_at="*(Nicht in {store}: {sections})*")

PROTOTYPE_ITEMS = [
    "Apfel",
    "apfel",
    "Äpfel",
    "Banane",
    "bananen",
    "Bananen ",
    "Vollmilch",
    "vollmilch",
    "Milch",
    "Mlich",
    "Rotkohl im Glas",
    "rotkohl glas",
    "Obergine",
    "Gin",
    "Edelstahlreiniger",
    "Xylophon",
    "blargh quux",
    "Blargh Quux",
    "Aspirin",
    "Aspirn",
    "Schraubenzieher",
    "Käse",
    "Gouda",
    "Reibe-Mozzarella",
    "Tomaten",
    "Gehackte Tomaten",
    "Tomatensoße",
    "Pepsi",
    "  ",
    "",
    "Ben & Jerry's",
    "Häagen-Dazs",
    "Fishsauce",
    "Milchh",
    "Edelstahlreiniger",
    "edelstahlreiniger",
    "Cola",
    "Kaffeebohnen",
    "kaffeebohnen",
    "Gurkensalat",
    "Pfefferminztee",
    "vollmilchschokolade",
    "Vollmilchschokolade",
    "edelstahlreinigerspray",
    "Apfelsaft",
]

PROTOTYPE_STORES = {
    "REWE": [
        "Obst",
        "Gemüse",
        "Milchprodukte",
        "Tomatensoße",
        "Süßwaren",
        "Tiefgefrorenes",
        "Sonstiges",
    ],
    "Apotheke": ["Apotheke", "Zahnputz"],
    "Drogerie": ["Reinigungsmittel", "Müll", "Alkohol", "Softdrinks", "Sonstiges"],
    "Asiamarkt": ["Asia", "Obst"],
}

# Rendered by the prototype (its German hint text, 2026-12-05); (count, lines).
PROTOTYPE_MARKDOWN = {
    "REWE": (
        17,
        [
            "*2026-12-05*  ",
            "*REWE*  ",
            "<br/>",
            "### Obst",
            "Apfel  ",
            "Banane *(Banane, bananen)*  ",
            "<br/>",
            "### Gemüse",
            "Aubergine *(Obergine)*  ",
            "Tomaten  ",
            "<br/>",
            "### Milchprodukte",
            "Geriebener Mozzarella *(Reibe-Mozzarella)*  ",
            "Gouda  ",
            "Käse  ",
            "Milch *(Milch, Mlich, Milchh)*  ",
            "Vollmilch  ",
            "<br/>",
            "### Tomatensoße",
            "Gehackte Tomaten  ",
            "Tomatensoße  ",
            "<br/>",
            "### Süßwaren",
            "Vollmilchschokolade  ",
            "<br/>",
            "### Tiefgefrorenes",
            "Ben & Jerry's  ",
            "Häagen-Dazs  ",
            "<br/>",
            "### Sonstiges",
            "blargh quux  ",
            "Gurkensalat  ",
            "Xylophon  ",
            "<br/>",
            (
                "*(Nicht in REWE: Alkohol, Apotheke, Asia, Baumarkt, Fruchtsäfte, "
                "Kaffee & Tee, Konserven, Reinigungsmittel, Softdrinks)*"
            ),
        ],
    ),
    "Apotheke": (
        1,
        [
            "*2026-12-05*  ",
            "*Apotheke*  ",
            "<br/>",
            "### Apotheke",
            "Aspirin *(Aspirin, Aspirn)*  ",
            "<br/>",
            (
                "*(Nicht in Apotheke: Alkohol, Asia, Baumarkt, Fruchtsäfte, Gemüse, "
                "Kaffee & Tee, Konserven, Milchprodukte, Obst, Reinigungsmittel, "
                "Softdrinks, Süßwaren, Tiefgefrorenes, Tomatensoße)*"
            ),
        ],
    ),
    "Drogerie": (
        8,
        [
            "*2026-12-05*  ",
            "*Drogerie*  ",
            "<br/>",
            "### Reinigungsmittel",
            "Edelstahlreiniger  ",
            "Edelstahlreinigerspray  ",
            "<br/>",
            "### Alkohol",
            "Gin  ",
            "<br/>",
            "### Softdrinks",
            "Cola  ",
            "Pepsi  ",
            "<br/>",
            "### Sonstiges",
            "blargh quux  ",
            "Gurkensalat  ",
            "Xylophon  ",
            "<br/>",
            (
                "*(Nicht in Drogerie: Apotheke, Asia, Baumarkt, Fruchtsäfte, Gemüse, "
                "Kaffee & Tee, Konserven, Milchprodukte, Obst, Süßwaren, "
                "Tiefgefrorenes, Tomatensoße)*"
            ),
        ],
    ),
    "Asiamarkt": (
        3,
        [
            "*2026-12-05*  ",
            "*Asiamarkt*  ",
            "<br/>",
            "### Asia",
            "Fischsauce *(Fishsauce)*  ",
            "<br/>",
            "### Obst",
            "Apfel  ",
            "Banane *(Banane, bananen)*  ",
            "<br/>",
            (
                "*(Nicht in Asiamarkt: Alkohol, Apotheke, Baumarkt, Fruchtsäfte, "
                "Gemüse, Kaffee & Tee, Konserven, Milchprodukte, Reinigungsmittel, "
                "Softdrinks, Süßwaren, Tiefgefrorenes, Tomatensoße)*"
            ),
        ],
    ),
}


@pytest.mark.parametrize("store_name", PROTOTYPE_STORES)
def test_markdown_equals_the_prototypes(de_catalog, store_name):
    ids = {section.name: section.id for section in de_catalog.sections}
    store = Store("s", store_name, [ids[name] for name in PROTOTYPE_STORES[store_name]])
    matches = Classifier(de_catalog).classify(PROTOTYPE_ITEMS)
    listing = render(matches, store, de_catalog, date(2026, 12, 5), TEXTS)
    count, expected = PROTOTYPE_MARKDOWN[store_name]
    assert listing.markdown == "\n".join(expected) + "\n"
    assert listing.count == count
