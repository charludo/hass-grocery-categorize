from datetime import date

import pytest

from grocery_categorize.core.catalog import FALLBACK_ID, Store
from grocery_categorize.core.classifier import Classifier, Match
from grocery_categorize.core.listing import ListingTexts, render

TEXTS = ListingTexts(no_items="_No items._", not_at="*(Not at {store}: {sections})*")
HEADER = ["*2026-12-05*  ", "*Shop*  ", "<br/>"]

CATS = {
    "Obst": [["Apfel", "boskop"], ["Banane"]],
    "Milchprodukte": [["Milch"], ["Käse"]],
    "Alkohol": [["Gin"], ["Wein"]],
    "Konserven": [["Rotkohl im Glas", "rotkohl glas"]],
}


@pytest.fixture
def catalog(make_catalog):
    return make_catalog(CATS)


@pytest.fixture
def ids(catalog):
    return {section.name: section.id for section in catalog.sections} | {"Other": FALLBACK_ID}


@pytest.fixture
def show(catalog, ids):
    def show(items, *sections, threshold=80):
        store = Store("shop", "Shop", [ids[name] for name in sections])
        matches = Classifier(catalog, threshold).classify(items)
        return render(matches, store, catalog, date(2026, 12, 5), TEXTS)

    return show


def lines(*body):
    return "\n".join([*HEADER, *body]) + "\n"


def test_inputs_for_one_key_collapse_with_every_distinct_spelling(show):
    listing = show(["Apfel", "äpfel", "Äpfel ", "Aepfel"], "Obst")
    assert listing.markdown == lines("### Obst", "Apfel *(Apfel, Aepfel)*  ", "<br/>")
    assert listing.count == 1


def test_inputs_equal_to_the_key_ignoring_case_and_spacing_show_only_the_key(show):
    listing = show(["apfel", "APFEL", " Apfel"], "Obst")
    assert listing.markdown == lines("### Obst", "Apfel  ", "<br/>")


def test_key_is_shown_as_stored(show):
    listing = show(["rotkohl im glas", "Rotkohl  im Glas"], "Konserven")
    assert listing.markdown == lines("### Konserven", "Rotkohl im Glas  ", "<br/>")


def test_alias_is_listed_under_its_key(show):
    assert show(["Rotkohl Glas"], "Konserven").markdown == lines(
        "### Konserven", "Rotkohl im Glas *(Rotkohl Glas)*  ", "<br/>"
    )


def test_groups_are_sorted_alphabetically(show):
    listing = show(["Banane", "Apfel", "banane"], "Obst")
    assert listing.markdown == lines("### Obst", "Apfel  ", "Banane  ", "<br/>")
    assert listing.count == 2


def test_sorting_ignores_case_and_sorts_umlauts_as_their_base_letter(show):
    listing = show(["banane", "Äpfel"], "Obst")
    assert listing.markdown == lines("### Obst", "Apfel  ", "Banane  ", "<br/>")


@pytest.mark.parametrize(
    ("item", "key", "shown"),
    [
        ("vollmilch", "Milch", "Vollmilch  "),
        ("Hafermilch", "Milch", "Hafermilch  "),
        ("Obergine", "Gin", "Gin *(Obergine)*  "),
        ("Milchh", "Milch", "Milch *(Milchh)*  "),
        ("Hafer Milch", "Milch", "Milch *(Hafer Milch)*  "),
        ("Vollmilch Milch", "Milch", "Milch *(Vollmilch Milch)*  "),
    ],
)
def test_compound_guards(catalog, item, key, shown):
    section = next(p.section for p in catalog.products if p.key == key)
    store = Store("shop", "Shop", [section])
    listing = render([Match(item, key, section, 100)], store, catalog, date(2026, 12, 5), TEXTS)
    assert listing.markdown == lines(f"### {catalog.section(section).name}", shown, "<br/>")


def test_compound_spellings_are_one_group_titled_from_the_first(show):
    listing = show(["vollmilch", "Vollmilch", "hafermilch"], "Milchprodukte", threshold=60)
    assert listing.markdown == lines("### Milchprodukte", "Hafermilch  ", "Vollmilch  ", "<br/>")


def test_unknown_items_stay_verbatim_and_dedupe_by_case(show):
    listing = show(["xYlophon", "Xylophon", "Blargh"], "Other")
    assert listing.markdown == lines("### Other", "Blargh  ", "xYlophon  ", "<br/>")
    assert listing.unknown == ["xYlophon", "Xylophon", "Blargh"]


def test_unknown_items_go_to_the_fallback_section_when_the_store_has_it(show):
    listing = show(["Apfel", "Xylophon"], "Obst", "Other")
    assert listing.markdown == lines(
        "### Obst", "Apfel  ", "<br/>", "### Other", "Xylophon  ", "<br/>"
    )


def test_unknown_items_are_dropped_silently_without_the_fallback_section(show):
    listing = show(["Apfel", "Xylophon"], "Obst")
    assert listing.markdown == lines("### Obst", "Apfel  ", "<br/>")
    assert listing.count == 1
    assert listing.unknown == ["Xylophon"]


def test_matched_items_of_missing_sections_are_hinted_sorted_and_not_counted(show):
    listing = show(["Apfel", "Gin", "Wein", "Käse", "Käse"], "Obst", "Other")
    assert listing.markdown == lines(
        "### Obst", "Apfel  ", "<br/>", "*(Not at Shop: Alkohol, Milchprodukte)*"
    )
    assert listing.count == 1


def test_sections_follow_the_store_order_and_empty_ones_are_omitted(show):
    listing = show(["Gin", "Apfel"], "Alkohol", "Milchprodukte", "Obst")
    assert listing.markdown == lines(
        "### Alkohol", "Gin  ", "<br/>", "### Obst", "Apfel  ", "<br/>"
    )


def test_no_hint_when_every_item_is_shown(show):
    assert "Not at" not in show(["Apfel"], "Obst").markdown


def test_a_product_in_the_fallback_section_counts_like_any_other(catalog, ids):
    catalog.save_product("Reis", [], FALLBACK_ID)
    matches = Classifier(catalog).classify(["Reis", "Apfel"])
    here = render(matches, Store("s", "Shop", [FALLBACK_ID]), catalog, date(2026, 12, 5), TEXTS)
    elsewhere = render(
        matches, Store("s", "Shop", [ids["Obst"]]), catalog, date(2026, 12, 5), TEXTS
    )
    assert here.markdown == lines("### Other", "Reis  ", "<br/>", "*(Not at Shop: Obst)*")
    assert elsewhere.markdown == lines("### Obst", "Apfel  ", "<br/>", "*(Not at Shop: Other)*")


def test_empty_list_has_the_same_header_and_a_notice(show):
    listing = show([" ", ""], "Obst")
    assert listing.markdown == lines("_No items._")
    assert (listing.count, listing.unknown) == (0, [])


def test_everything_dropped_leaves_just_the_header(show):
    assert show(["Xylophon"], "Obst").markdown == lines()
