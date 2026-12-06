import pytest
from homeassistant.setup import async_setup_component
from shop import LIST, Client, add_entry, add_list, render


async def editor(hass, items=(), **kwargs):
    await add_list(hass, items=items)
    entry = await add_entry(hass, **kwargs)
    return entry.runtime_data, await Client.create(hass)


def error_key(result):
    assert not result["success"]
    return result["error"]["translation_key"], result["error"]["translation_placeholders"]


async def test_subscribe_sends_the_editor_state_and_pushes_after_every_change(hass):
    coordinator, client = await editor(
        hass, yaml={"stores": [{"name": "Markt", "sections": ["Other"]}]}
    )
    assert (await client.call("subscribe"))["success"]
    [state] = client.events()
    assert state["fallback"] == "fallback" and state["todo_entity"] == LIST
    assert state["default_icon"] == "mdi:cart-outline"
    assert [s["name"] for s in state["sections"]] == ["Other"]
    assert [(s["name"], s["yaml"]) for s in state["stores"]] == [("Markt", True)]
    assert state["last"] is None

    await client.call("section/save", name="Obst")
    assert [s["name"] for s in client.events()[-1]["sections"]] == ["Other", "Obst"]
    assert len(client.events()) == 2


async def test_the_pushed_state_carries_the_re_rendered_list(hass):
    coordinator, client = await editor(
        hass, items=["Apfel"], yaml={"stores": [{"name": "Markt", "sections": ["Other"]}]}
    )
    await render(hass, "Markt")
    await client.call("subscribe")
    await client.call("product/save", key="Apfel", aliases=[], section="fallback")
    await client.call("section/save", name="Obst")
    assert "Apfel" in client.events()[-1]["last"]["markdown"]


async def test_unsubscribing_stops_the_pushes(hass):
    coordinator, client = await editor(hass)
    await client.call("subscribe")
    client.connection.subscriptions[client.last_id]()
    await client.call("section/save", name="Obst")
    assert len(client.events()) == 1


async def test_nothing_works_without_a_loaded_entry(hass):
    assert await async_setup_component(hass, "grocery_categorize", {})
    client = await Client.create(hass)
    for command in ("subscribe", "review"):
        assert error_key(await client.call(command))[0] == "not_loaded"
    assert error_key(await client.call("section/save", name="x"))[0] == "not_loaded"


MUTATIONS = [
    ("section/save", {"name": "x"}),
    ("section/delete", {"section_id": "x"}),
    ("section/reorder", {"ids": []}),
    ("section/split", {"section_id": "x", "name": "x", "products": []}),
    ("product/save", {"key": "x", "aliases": [], "section": "fallback"}),
    ("product/add_alias", {"key": "x", "alias": "y"}),
    ("product/delete", {"key": "x"}),
    ("store/save", {"name": "x", "sections": []}),
    ("store/delete", {"store_id": "x"}),
    ("store/reorder", {"ids": []}),
    ("review/dismiss", {"item": "x"}),
    ("review", {}),
]


@pytest.mark.parametrize(("command", "data"), MUTATIONS)
async def test_only_admins_edit(hass, command, data):
    coordinator, _ = await editor(hass)
    client = await Client.create(hass, admin=False)
    result = await client.call(command, **data)
    assert not result["success"] and result["error"]["code"] == "unauthorized"
    assert [s.name for s in coordinator.catalog.sections] == ["Other"]


async def test_everyone_may_read_the_state(hass):
    coordinator, _ = await editor(hass)
    client = await Client.create(hass, admin=False)
    assert (await client.call("subscribe"))["success"]


async def test_sections(hass):
    coordinator, client = await editor(hass)
    catalog = coordinator.catalog
    created = (await client.call("section/save", name=" Obst "))["result"]["id"]
    assert catalog.section(created).name == "Obst"
    await client.call("section/save", section_id=created, name="Früchte")
    assert catalog.section(created).name == "Früchte"
    other = (await client.call("section/save", name="Gemüse"))["result"]["id"]
    await client.call("section/reorder", ids=["fallback", other, created])
    assert [s.id for s in catalog.sections] == ["fallback", other, created]


async def test_deleting_a_section_moves_or_deletes_its_products(hass):
    coordinator, client = await editor(hass)
    catalog = coordinator.catalog
    obst = catalog.add_section("Obst").id
    gemuese = catalog.add_section("Gemüse").id
    catalog.save_product("Apfel", [], obst)
    catalog.save_product("Kohl", [], gemuese)
    await client.call("section/delete", section_id=obst, move_to="fallback")
    assert catalog.product("Apfel").section == "fallback"
    await client.call("section/delete", section_id=gemuese)
    assert [p.key for p in catalog.products] == ["Apfel"]


async def test_products(hass):
    coordinator, client = await editor(hass)
    catalog = coordinator.catalog
    await client.call("product/save", key="Apfel", aliases=["Boskop"], section="fallback")
    await client.call(
        "product/save", key="Birne", aliases=[], section="fallback", previous_key="Apfel"
    )
    assert [(p.key, p.aliases) for p in catalog.products] == [("Birne", [])]
    await client.call("product/delete", key="Birne")
    assert catalog.products == []


async def test_a_saved_product_changes_the_classification_and_the_list(hass):
    coordinator, client = await editor(
        hass, items=["Xylophon"], yaml={"stores": [{"name": "Markt", "sections": ["Musik"]}]}
    )
    music = (await client.call("section/save", name="Musik"))["result"]["id"]
    assert "Musik" not in (await render(hass, "Markt"))["markdown"]
    await client.call("product/save", key="Xylophon", aliases=[], section=music)
    assert "### Musik\nXylophon" in coordinator.data.markdown


async def test_stores(hass):
    coordinator, client = await editor(hass)
    catalog = coordinator.catalog
    created = (
        await client.call("store/save", name="REWE", sections=["fallback"], color="#ff0000")
    )["result"]["id"]
    store = catalog.store(created)
    assert (store.name, store.icon, store.color) == ("REWE", "mdi:cart-outline", "#ff0000")
    await client.call(
        "store/save", store_id=created, name="Edeka", icon="mdi:store", color=None, sections=[]
    )
    assert (store.name, store.icon, store.color, store.sections) == ("Edeka", "mdi:store", None, [])
    await client.call("store/delete", store_id=created)
    assert catalog.stores == []


async def test_yaml_stores_cannot_be_changed(hass):
    coordinator, client = await editor(
        hass, yaml={"stores": [{"name": "Markt", "sections": ["Other"]}]}
    )
    yaml_id = coordinator.stores()[0].id
    saved = await client.call("store/save", store_id=yaml_id, name="x", sections=[])
    assert error_key(saved)[0] == "yaml_store"
    assert error_key(await client.call("store/delete", store_id=yaml_id))[0] == "yaml_store"


@pytest.mark.parametrize(
    ("command", "data", "expected"),
    [
        (
            "product/save",
            {"key": "Birne", "aliases": ["apfel"], "section": "fallback"},
            ("duplicate_form", {"form": "apfel", "product": "Apfel"}),
        ),
        ("section/save", {"name": " other "}, ("duplicate_name", {"name": " other "})),
        ("section/save", {"name": " "}, ("empty_name", {"name": " "})),
        ("section/delete", {"section_id": "fallback"}, ("fallback_section", {"name": "fallback"})),
        ("section/delete", {"section_id": "nope"}, ("unknown_section", {"name": "nope"})),
        (
            "product/save",
            {"key": "Birne", "aliases": [], "section": "nope"},
            ("unknown_section", {"name": "nope"}),
        ),
        ("product/delete", {"key": "nope"}, ("unknown_product", {"name": "nope"})),
        (
            "store/delete",
            {"store_id": "nope"},
            ("unknown_store", {"store": "nope", "stores": "-"}),
        ),
    ],
)
async def test_errors_are_translated(hass, command, data, expected):
    coordinator, client = await editor(hass)
    coordinator.catalog.save_product("Apfel", [], "fallback")
    result = await client.call(command, **data)
    assert result["error"]["code"] == "home_assistant_error"
    assert result["error"]["translation_domain"] == "grocery_categorize"
    assert error_key(result) == expected


async def test_a_refused_change_leaves_the_catalog_alone(hass):
    coordinator, client = await editor(hass)
    coordinator.catalog.save_product("Apfel", [], "fallback")
    await client.call("product/save", key="Birne", aliases=["apfel"], section="fallback")
    assert [p.key for p in coordinator.catalog.products] == ["Apfel"]


async def test_review_lists_the_unmatched_items_with_candidates(hass):
    coordinator, client = await editor(hass, items=["Apfel", "Xylophon", "Bananne"])
    catalog = coordinator.catalog
    catalog.save_product("Apfel", [], "fallback")
    catalog.save_product("Banane", [], "fallback")
    await coordinator.async_catalog_changed()
    review = (await client.call("review"))["result"]
    assert [m["item"] for m in review["matched"]] == ["Apfel", "Bananne"]
    assert review["matched"][0]["product"] == "Apfel"
    assert [m["close_call"] for m in review["matched"]] == [False, False]
    [unmatched] = review["unmatched"]
    assert unmatched["item"] == "Xylophon" and len(unmatched["candidates"]) == 2
    assert {"product", "section", "score"} <= unmatched["candidates"][0].keys()


async def test_review_marks_only_inexact_matches_near_the_threshold_as_close_call(hass):
    items = ["Apfel", "äpfel", " APFEL ", "Apfell"]
    coordinator, client = await editor(hass, items=items, options={"threshold": 85})
    coordinator.catalog.save_product("Apfel", ["boskop"], "fallback")
    await coordinator.async_catalog_changed()
    matched = (await client.call("review"))["result"]["matched"]
    assert {m["item"]: m["close_call"] for m in matched} == {
        "Apfel": False,
        "äpfel": False,
        "APFEL": False,
        "Apfell": True,
    }


async def test_review_includes_what_the_last_render_could_not_place(hass):
    coordinator, client = await editor(
        hass, items=["Xylophon"], yaml={"stores": [{"name": "Markt", "sections": ["Other"]}]}
    )
    await render(hass, "Markt")
    await hass.services.async_call(
        "todo", "remove_item", {"entity_id": LIST, "item": ["Xylophon"]}, blocking=True
    )
    review = (await client.call("review"))["result"]
    assert [e["item"] for e in review["unmatched"]] == ["Xylophon"]
    assert review["matched"] == []


async def test_a_dismissed_item_returns_with_the_next_render(hass):
    coordinator, client = await editor(
        hass, items=["Xylophon"], yaml={"stores": [{"name": "Markt", "sections": ["Other"]}]}
    )
    await client.call("review/dismiss", item=" Xylophon ")
    assert (await client.call("review"))["result"]["unmatched"] == []
    await client.call("section/save", name="Musik")
    assert (await client.call("review"))["result"]["unmatched"] == []
    await render(hass, "Markt")
    assert len((await client.call("review"))["result"]["unmatched"]) == 1


async def test_a_render_pushes_the_new_last_list(hass):
    coordinator, client = await editor(
        hass, items=["Apfel"], yaml={"stores": [{"name": "Markt", "sections": ["Other"]}]}
    )
    await client.call("subscribe")
    result = await render(hass, "Markt")
    await hass.async_block_till_done()
    assert client.events()[-1]["last"] == result


async def test_splitting_a_section(hass):
    coordinator, client = await editor(hass)
    catalog = coordinator.catalog
    obst = catalog.add_section("Obst").id
    catalog.save_product("Apfel", [], obst)
    catalog.save_product("Banane", [], obst)
    result = await client.call(
        "section/split", section_id=obst, name="Südfrüchte", products=["Banane"]
    )
    new = result["result"]["id"]
    assert [s.name for s in catalog.sections] == ["Other", "Obst", "Südfrüchte"]
    assert catalog.product("Banane").section == new
    assert catalog.product("Apfel").section == obst

    failed = await client.call("section/split", section_id=obst, name="Obst", products=["Apfel"])
    assert error_key(failed)[0] == "duplicate_name"
    failed = await client.call("section/split", section_id=obst, name="Neu", products=["Banane"])
    assert error_key(failed)[0] == "unknown_product"
    for args, key in [
        (dict(section_id=obst, name=" ", products=["Apfel"]), "empty_name"),
        (dict(section_id=obst, name="Neu", products=[]), "no_products"),
        (dict(section_id="fallback", name="Neu", products=["Apfel"]), "fallback_section"),
        (dict(section_id="nope", name="Neu", products=["Apfel"]), "unknown_section"),
    ]:
        assert error_key(await client.call("section/split", **args))[0] == key
    assert [s.name for s in catalog.sections] == ["Other", "Obst", "Südfrüchte"]


async def test_adding_an_alias_is_idempotent_for_the_products_own_forms(hass):
    coordinator, client = await editor(hass)
    catalog = coordinator.catalog
    catalog.save_product("Apfel", ["boskop"], "fallback")
    catalog.save_product("Birne", [], "fallback")
    assert (await client.call("product/add_alias", key="Apfel", alias="Elstar"))["success"]
    for alias in ("Apfel", " ÄPFEL ", "elstar"):
        assert (await client.call("product/add_alias", key="Apfel", alias=alias))["success"]
    assert catalog.product("Apfel").aliases == ["boskop", "Elstar"]
    assert error_key(await client.call("product/add_alias", key="Apfel", alias="birne"))[0] == (
        "duplicate_form"
    )
    assert error_key(await client.call("product/add_alias", key="Nope", alias="x"))[0] == (
        "unknown_product"
    )


async def test_reordering_stores_changes_the_order_the_stores_are_listed_in(hass):
    coordinator, client = await editor(
        hass, yaml={"stores": [{"name": "Markt", "sections": ["Other"]}]}
    )
    first = (await client.call("store/save", name="Lidl", sections=[]))["result"]["id"]
    second = (await client.call("store/save", name="dm", sections=[]))["result"]["id"]
    assert (await client.call("store/reorder", ids=[second, first]))["success"]
    assert [s.name for s in coordinator.stores()] == ["Markt", "dm", "Lidl"]
    assert not (await client.call("store/reorder", ids=[first]))["success"]
    yaml_id = next(s.id for s in coordinator.stores() if s.name == "Markt")
    assert error_key(await client.call("store/reorder", ids=[yaml_id, first, second]))[0] == (
        "yaml_store"
    )
