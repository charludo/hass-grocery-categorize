import pytest

from grocery_categorize.core.catalog import (
    FALLBACK_ID,
    Catalog,
    DuplicateForm,
    DuplicateName,
    EmptyName,
    FallbackSection,
    NoProducts,
    UnknownProduct,
    UnknownSection,
    UnknownStore,
)


@pytest.fixture
def catalog(make_catalog):
    catalog = make_catalog(
        {"Obst": [["Apfel", "boskop"], ["Banane"]], "Milch": [["Joghurt"]]}, fallback="Sonstiges"
    )
    catalog.save_store("REWE", [s.id for s in catalog.sections], color="red")
    return catalog


def section_id(catalog, name):
    return next(section.id for section in catalog.sections if section.name == name)


def test_empty_catalog_has_only_the_fallback():
    catalog = Catalog.empty("Other")
    assert [(s.id, s.name) for s in catalog.sections] == [(FALLBACK_ID, "Other")]
    assert catalog.products == [] and catalog.stores == []


def test_round_trip(catalog):
    data = catalog.to_dict()
    assert Catalog.from_dict(data).to_dict() == data
    assert data["products"][0] == {
        "key": "Apfel",
        "aliases": ["boskop"],
        "section": section_id(catalog, "Obst"),
        "origin": None,
    }
    assert data["stores"][0]["icon"] == "mdi:cart-outline"


def test_from_dict_validates(catalog):
    data = catalog.to_dict()
    data["products"][1]["aliases"].append("APFEL")
    with pytest.raises(DuplicateForm):
        Catalog.from_dict(data)
    data = catalog.to_dict()
    data["sections"] = data["sections"][1:]
    with pytest.raises(UnknownSection):
        Catalog.from_dict(data)


def test_duplicate_forms_are_rejected_after_normalising(catalog):
    with pytest.raises(DuplicateForm) as error:
        catalog.save_product("Ape", ["Äpfel"], FALLBACK_ID)
    assert (error.value.form, error.value.owner) == ("Äpfel", "Apfel")
    with pytest.raises(DuplicateForm):
        catalog.save_product("Ben-Jerry", ["ben & jerry"], FALLBACK_ID)
    with pytest.raises(DuplicateForm):
        catalog.save_product("apfel", [], FALLBACK_ID)


def test_empty_forms_are_rejected(catalog):
    with pytest.raises(EmptyName):
        catalog.save_product("  - ", [], FALLBACK_ID)


def test_blank_aliases_are_dropped(catalog):
    assert catalog.save_product("Tee", ["", " tea "], FALLBACK_ID).aliases == ["tea"]


def test_saving_a_product_edits_it_in_place(catalog):
    moved = catalog.save_product(
        "Äpfel", ["birne", "obst"], section_id(catalog, "Milch"), previous_key="Apfel"
    )
    assert catalog.products[0] is moved
    assert (moved.key, moved.aliases, moved.section) == (
        "Äpfel",
        ["birne", "obst"],
        section_id(catalog, "Milch"),
    )


def test_editing_keeps_the_origin(make_catalog):
    catalog = make_catalog({"Obst": []})
    catalog.save_product("Apfel", [], section_id(catalog, "Obst"), origin="Apfel")
    assert catalog.save_product("Birne", [], FALLBACK_ID, previous_key="Apfel").origin == "Apfel"


def test_product_must_live_in_a_known_section(catalog):
    with pytest.raises(UnknownSection):
        catalog.save_product("Tee", [], "nowhere")


def test_unknown_product_edit_and_delete(catalog):
    with pytest.raises(UnknownProduct):
        catalog.save_product("Tee", [], FALLBACK_ID, previous_key="Kaffee")
    with pytest.raises(UnknownProduct):
        catalog.delete_product("Kaffee")


def test_delete_product(catalog):
    catalog.delete_product("Apfel")
    assert [p.key for p in catalog.products] == ["Banane", "Joghurt"]
    catalog.save_product("Apfel", ["boskop"], FALLBACK_ID)


def test_section_names_are_unique_ignoring_case(catalog):
    with pytest.raises(DuplicateName):
        catalog.add_section(" obst ")
    with pytest.raises(DuplicateName):
        catalog.rename_section(section_id(catalog, "Milch"), "OBST")
    with pytest.raises(EmptyName):
        catalog.add_section("  ")


def test_rename_section(catalog):
    obst = section_id(catalog, "Obst")
    catalog.rename_section(obst, "Früchte")
    catalog.rename_section(obst, "Früchte")
    assert catalog.section(obst).name == "Früchte"
    catalog.rename_section(FALLBACK_ID, "Rest")
    assert catalog.section(FALLBACK_ID).name == "Rest"


def test_reorder_sections(catalog):
    ids = [s.id for s in reversed(catalog.sections)]
    catalog.reorder_sections(ids)
    assert [s.id for s in catalog.sections] == ids
    with pytest.raises(UnknownSection):
        catalog.reorder_sections(ids[1:])


def test_fallback_cannot_be_deleted(catalog):
    with pytest.raises(FallbackSection):
        catalog.delete_section(FALLBACK_ID)


def test_delete_section_moves_its_products(catalog):
    obst = section_id(catalog, "Obst")
    catalog.delete_section(obst, move_to=FALLBACK_ID)
    assert {p.key: p.section for p in catalog.products}["Banane"] == FALLBACK_ID


def test_delete_section_deletes_its_products(catalog):
    catalog.delete_section(section_id(catalog, "Obst"))
    assert [p.key for p in catalog.products] == ["Joghurt"]


def test_delete_section_leaves_the_stores(catalog):
    obst = section_id(catalog, "Obst")
    catalog.delete_section(obst, move_to=FALLBACK_ID)
    assert obst not in catalog.stores[0].sections
    assert len(catalog.stores[0].sections) == 2


def test_delete_section_into_an_unknown_section_changes_nothing(catalog):
    with pytest.raises(UnknownSection):
        catalog.delete_section(section_id(catalog, "Obst"), move_to="nowhere")
    assert len(catalog.products) == 3


def test_delete_section_cannot_move_into_itself(catalog):
    obst = section_id(catalog, "Obst")
    with pytest.raises(UnknownSection):
        catalog.delete_section(obst, move_to=obst)
    assert len(catalog.products) == 3


def test_store_names_are_unique(catalog):
    with pytest.raises(DuplicateName):
        catalog.save_store("rewe", [FALLBACK_ID])


def test_store_sections_must_exist(catalog):
    with pytest.raises(UnknownSection):
        catalog.save_store("Edeka", ["nowhere"])


def test_save_and_delete_store(catalog):
    store = catalog.stores[0]
    saved = catalog.save_store("REWE City", [FALLBACK_ID], "mdi:store", None, store.id)
    assert saved is store
    assert (store.name, store.sections, store.icon, store.color) == (
        "REWE City",
        [FALLBACK_ID],
        "mdi:store",
        None,
    )
    catalog.delete_store(store.id)
    assert catalog.stores == []
    with pytest.raises(UnknownStore):
        catalog.delete_store(store.id)


def test_split_section_moves_the_products_into_a_new_section_after_it(catalog):
    obst = section_id(catalog, "Obst")
    new = catalog.split_section(obst, " Südfrüchte ", ["Banane"])
    assert new.name == "Südfrüchte" and new.origin is None
    assert [s.name for s in catalog.sections] == ["Sonstiges", "Obst", "Südfrüchte", "Milch"]
    assert catalog.product("Banane").section == new.id
    assert catalog.product("Apfel").section == obst


def test_split_section_puts_the_new_section_after_it_in_the_stores_that_list_it(catalog):
    obst = section_id(catalog, "Obst")
    catalog.save_store("Markt", [obst])
    catalog.save_store("Kiosk", [section_id(catalog, "Milch")])
    new = catalog.split_section(obst, "Südfrüchte", ["Banane"])
    rewe, markt, kiosk = (store.sections for store in catalog.stores)
    assert rewe.index(new.id) == rewe.index(obst) + 1
    assert markt == [obst, new.id]
    assert new.id not in kiosk


def test_split_section_changes_nothing_when_it_fails(catalog):
    obst = section_id(catalog, "Obst")
    before = catalog.to_dict()
    for args in [
        (obst, "Obst", ["Banane"]),
        (obst, " ", ["Banane"]),
        (obst, "Neu", ["Joghurt"]),
        (obst, "Neu", ["Nope"]),
        (obst, "Neu", []),
        (FALLBACK_ID, "Neu", ["Banane"]),
        ("nope", "Neu", []),
    ]:
        with pytest.raises(
            (DuplicateName, EmptyName, FallbackSection, NoProducts, UnknownProduct, UnknownSection)
        ):
            catalog.split_section(*args)
        assert catalog.to_dict() == before


def test_reorder_stores(catalog):
    catalog.save_store("Lidl", [])
    catalog.save_store("dm", [])
    ids = [store.id for store in reversed(catalog.stores)]
    catalog.reorder_stores(ids)
    assert [store.id for store in catalog.stores] == ids
    with pytest.raises(UnknownStore):
        catalog.reorder_stores(ids[1:])
