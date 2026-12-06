import json

import pytest
import standin

from grocery_categorize.core.catalog import (
    FALLBACK_ID,
    Catalog,
    DuplicateForm,
    DuplicateName,
    EmptyName,
)
from grocery_categorize.core.seed import ShippedData, Snapshot, merge


def shipped(sections, version=1, fallback="Rest", names=None):
    names = names or {}
    return ShippedData.from_dict(
        "xx",
        {
            "version": version,
            "fallback": fallback,
            "sections": [
                {"key": key, "name": names.get(key, key), "products": rows}
                for key, rows in sections.items()
            ],
        },
    )


V1 = {
    "Obst": [["Apfel", "boskop"], ["Banane", "bananen"]],
    "Milch": [["Käse", "kaese"]],
}


@pytest.fixture
def seeded():
    catalog = Catalog.empty("Other")
    return catalog, merge(catalog, shipped(V1), None)


def where(catalog):
    sections = {section.id: section.name for section in catalog.sections}
    return {p.key: (sections[p.section], p.aliases, p.origin) for p in catalog.products}


@pytest.mark.parametrize("path", sorted((standin.PACKAGE / "data").glob("*.json")), ids=str)
def test_every_shipped_file_loads(path):
    data = ShippedData.load(path)
    assert data.language == path.stem
    assert json.loads(path.read_text())["fallback"] == data.fallback


@pytest.mark.parametrize(
    ("sections", "error"),
    [
        ({"A": [["x", "X"]]}, DuplicateForm),
        ({"A": [["x"]], "B": [["y", " X "]]}, DuplicateForm),
        ({"A": [["a-b"]], "B": [["a b"]]}, DuplicateForm),
        ({"A": [["x", " "]]}, EmptyName),
        ({"A": [["x"]], "a": [["y"]]}, DuplicateName),
        ({"Rest": [["x"]]}, DuplicateName),
    ],
)
def test_invalid_shipped_data_is_rejected(sections, error):
    with pytest.raises(error):
        shipped(sections)


def test_first_seeding_fills_the_catalog_and_names_the_fallback(seeded):
    catalog, snapshot = seeded
    assert [section.name for section in catalog.sections] == ["Rest", "Obst", "Milch"]
    assert catalog.section(FALLBACK_ID).name == "Rest"
    assert [section.origin for section in catalog.sections] == [None, "Obst", "Milch"]
    assert where(catalog) == {
        "Apfel": (("Obst", ["boskop"], "Apfel")),
        "Banane": ("Obst", ["bananen"], "Banane"),
        "Käse": ("Milch", ["kaese"], "Käse"),
    }
    assert snapshot == Snapshot(
        "xx",
        1,
        {"Obst": "Obst", "Milch": "Milch"},
        {"Apfel": ["boskop"], "Banane": ["bananen"], "Käse": ["kaese"]},
    )


def test_snapshot_round_trips(seeded):
    snapshot = seeded[1]
    assert Snapshot.from_dict(snapshot.to_dict()) == snapshot


def test_merging_the_same_file_again_changes_nothing(seeded):
    catalog, snapshot = seeded
    before = catalog.to_dict()
    assert merge(catalog, shipped(V1, version=2), snapshot) == Snapshot(
        "xx", 2, snapshot.sections, snapshot.products
    )
    assert catalog.to_dict() == before


def test_the_fallback_is_only_renamed_by_the_first_seeding(seeded):
    catalog, snapshot = seeded
    catalog.rename_section(FALLBACK_ID, "Misc")
    merge(catalog, shipped(V1, version=2, fallback="Else"), snapshot)
    assert catalog.section(FALLBACK_ID).name == "Misc"


def test_seeding_a_catalog_that_already_has_the_name_keeps_it():
    catalog = Catalog.empty("Rest")
    merge(catalog, shipped(V1), None)
    assert catalog.section(FALLBACK_ID).name == "Rest"


def test_new_sections_are_appended_in_file_order_with_their_products(seeded):
    catalog, snapshot = seeded
    update = {**V1, "Brot": [["Roggenbrot"]], "Fisch": [["Lachs", "salmon"]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert [section.name for section in catalog.sections] == [
        "Rest",
        "Obst",
        "Milch",
        "Brot",
        "Fisch",
    ]
    assert where(catalog)["Lachs"] == ("Fisch", ["salmon"], "Lachs")
    assert [p.key for p in catalog.products][-2:] == ["Roggenbrot", "Lachs"]


def test_a_new_section_links_to_the_users_section_of_that_name():
    catalog = Catalog.empty("Other")
    own = catalog.add_section("obst")
    catalog.save_product("Kiwi", [], own.id)
    merge(catalog, shipped({"Obst": [["Apfel"], ["Kiwi", "kiwis"]]}), None)
    assert [section.name for section in catalog.sections] == ["Rest", "obst"]
    assert own.origin == "Obst"
    assert where(catalog)["Apfel"][0] == "obst"
    assert where(catalog)["Kiwi"] == ("obst", ["kiwis"], "Kiwi")


def test_a_new_section_links_by_origin_even_when_renamed(seeded):
    catalog, snapshot = seeded
    update = {**V1, "Gemüse": [["Möhre"]]}
    catalog.add_section("Veg", origin="Gemüse")
    merge(catalog, shipped(update, version=2), snapshot)
    assert where(catalog)["Möhre"][0] == "Veg"
    assert len(catalog.sections) == 4


def test_sections_the_user_renamed_are_not_touched(seeded):
    catalog, snapshot = seeded
    section = next(s for s in catalog.sections if s.origin == "Obst")
    catalog.rename_section(section.id, "Früchte")
    update = {**V1, "Obst": [*V1["Obst"], ["Kiwi"]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert [s.name for s in catalog.sections] == ["Rest", "Früchte", "Milch"]
    assert where(catalog)["Kiwi"][0] == "Früchte"


def test_sections_the_user_deleted_stay_deleted_with_their_new_products(seeded):
    catalog, snapshot = seeded
    section = next(s for s in catalog.sections if s.origin == "Milch")
    catalog.delete_section(section.id)
    update = {**V1, "Milch": [*V1["Milch"], ["Quark"]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert [s.name for s in catalog.sections] == ["Rest", "Obst"]
    assert "Quark" not in where(catalog)


def test_found_products_gain_only_the_aliases_added_since_the_snapshot(seeded):
    catalog, snapshot = seeded
    catalog.product("Apfel").aliases.remove("boskop")
    update = {**V1, "Obst": [["Apfel", "boskop", "aepfel"], *V1["Obst"][1:]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert catalog.product("Apfel").aliases == ["aepfel"]


def test_found_products_keep_their_key_section_and_own_aliases(seeded):
    catalog, snapshot = seeded
    catalog.save_product("Äpfel", ["mein alias"], catalog.sections[2].id, previous_key="Apfel")
    update = {**V1, "Obst": [["Apfel", "boskop", "aepfel"], *V1["Obst"][1:]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert where(catalog)["Äpfel"] == ("Milch", ["mein alias", "aepfel"], "Apfel")
    assert "Apfel" not in where(catalog)


def test_new_aliases_that_are_already_a_form_anywhere_are_skipped(seeded):
    catalog, snapshot = seeded
    catalog.product("Banane").aliases.append("Gelb-Frucht")
    update = {**V1, "Obst": [["Apfel", "boskop", "gelb frucht", "neu"], *V1["Obst"][1:]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert catalog.product("Apfel").aliases == ["boskop", "neu"]


def test_products_are_found_by_key_ignoring_case_and_then_linked():
    catalog = Catalog.empty("Other")
    own = catalog.add_section("Eigen")
    catalog.save_product("apfel", ["mein"], own.id)
    merge(catalog, shipped({"Obst": [["Apfel", "boskop"]]}), None)
    assert where(catalog) == {"apfel": ("Eigen", ["mein", "boskop"], "Apfel")}


def test_products_the_user_deleted_are_not_brought_back_even_with_new_aliases(seeded):
    catalog, snapshot = seeded
    catalog.delete_product("Banane")
    update = {**V1, "Obst": [["Apfel", "boskop"], ["Banane", "bananen", "banana"]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert "Banane" not in where(catalog)


def test_new_products_land_in_their_section_with_their_origin(seeded):
    catalog, snapshot = seeded
    update = {**V1, "Obst": [*V1["Obst"], ["Kiwi", "kiwis"]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert where(catalog)["Kiwi"] == ("Obst", ["kiwis"], "Kiwi")


def test_a_new_product_whose_key_is_already_a_form_is_skipped(seeded):
    catalog, snapshot = seeded
    catalog.product("Apfel").aliases.append("Kiwi")
    update = {**V1, "Obst": [*V1["Obst"], ["kiwi", "kiwis"]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert "kiwi" not in where(catalog)
    assert "kiwis" not in catalog.product("Apfel").aliases


def test_a_new_products_colliding_aliases_are_dropped(seeded):
    catalog, snapshot = seeded
    catalog.product("Banane").aliases.append("Gelbfrucht")
    update = {**V1, "Obst": [*V1["Obst"], ["Kiwi", "gelbfrucht", "kiwis"]]}
    merge(catalog, shipped(update, version=2), snapshot)
    assert where(catalog)["Kiwi"] == ("Obst", ["kiwis"], "Kiwi")


def test_products_and_aliases_removed_from_the_file_stay(seeded):
    catalog, snapshot = seeded
    update = {"Obst": [["Apfel"]]}
    result = merge(catalog, shipped(update, version=2), snapshot)
    assert where(catalog)["Apfel"][1] == ["boskop"]
    assert "Banane" in where(catalog)
    assert result.products == {"Apfel": []}
    assert result.sections == {"Obst": "Obst"}


def test_a_new_section_links_to_a_user_section_of_that_name_whatever_its_origin(seeded):
    catalog, snapshot = seeded
    own = catalog.add_section(" gemüse ", origin="Veg")
    merge(catalog, shipped({**V1, "Gemüse": [["Möhre"]]}, version=2), snapshot)
    assert own.origin == "Veg"
    assert where(catalog)["Möhre"][0] == "gemüse"
    assert len(catalog.sections) == 4


def test_first_seeding_keeps_the_fallback_name_when_a_section_has_the_shipped_one():
    catalog = Catalog.empty("Other")
    catalog.add_section("rest")
    merge(catalog, shipped(V1), None)
    assert catalog.section(FALLBACK_ID).name == "Other"
    assert [section.name for section in catalog.sections] == ["Other", "rest", "Obst", "Milch"]


def test_products_with_another_origin_are_not_linked_by_key():
    catalog = Catalog.empty("Other")
    own = catalog.add_section("Eigen")
    catalog.save_product("Apfel", [], own.id, origin="Elstar")
    merge(catalog, shipped({"Obst": [["Apfel", "boskop"]]}), None)
    assert where(catalog)["Apfel"] == ("Eigen", [], "Elstar")


def test_an_empty_fallback_is_rejected():
    with pytest.raises(EmptyName):
        shipped(V1, fallback=" ")


def test_renamed_shipped_sections_keep_their_section_and_products(seeded):
    catalog, snapshot = seeded
    update = {**V1, "Obst": [*V1["Obst"], ["Kiwi"]]}
    names = {"Obst": "Obst & Co", "Milch": "Milch & Käse"}
    new = merge(catalog, shipped(update, version=2, names=names), snapshot)
    assert [s.name for s in catalog.sections] == ["Rest", "Obst & Co", "Milch & Käse"]
    assert [s.origin for s in catalog.sections] == [None, "Obst", "Milch"]
    assert where(catalog)["Kiwi"][0] == "Obst & Co"
    assert new.sections == {"Obst": "Obst & Co", "Milch": "Milch & Käse"}


def test_a_section_the_user_renamed_keeps_the_users_name_when_the_file_renames_it(seeded):
    catalog, snapshot = seeded
    section = next(s for s in catalog.sections if s.origin == "Obst")
    catalog.rename_section(section.id, "Früchte")
    merge(catalog, shipped(V1, version=2, names={"Obst": "Obst & Co"}), snapshot)
    assert [s.name for s in catalog.sections] == ["Rest", "Früchte", "Milch"]


def test_a_file_rename_is_skipped_when_the_name_is_taken(seeded):
    catalog, snapshot = seeded
    catalog.add_section("Obst & Co")
    merge(catalog, shipped(V1, version=2, names={"Obst": "Obst & Co"}), snapshot)
    assert [s.name for s in catalog.sections] == ["Rest", "Obst", "Milch", "Obst & Co"]


def test_shipped_section_keys_must_be_unique_and_not_empty():
    for keys in (["a", "a"], ["a", " "]):
        data = {
            "version": 1,
            "fallback": "Rest",
            "sections": [{"key": k, "name": f"S{i}", "products": []} for i, k in enumerate(keys)],
        }
        with pytest.raises(EmptyName):
            ShippedData.from_dict("xx", data)
