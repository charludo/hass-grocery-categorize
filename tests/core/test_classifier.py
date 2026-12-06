import pytest

from grocery_categorize.core.classifier import Classifier, Match

CATS = {
    "Milchprodukte": [["Milch"], ["Vollmilch"], ["Joghurt"], ["Käse"], ["Vollmilch h"]],
    "Obst": [["Apfel", "boskop"], ["Banane"], ["Trauben"]],
    "Backwaren": [["Brot"], ["Brötchen"], ["Kuchen"], ["Roggenbrot"]],
}


def by_item(matches):
    return {m.item: m for m in matches}


@pytest.fixture
def names():
    return lambda catalog: {section.id: section.name for section in catalog.sections}


def test_clean_inputs(make_catalog, names):
    catalog = make_catalog(CATS)
    matches = by_item(Classifier(catalog).classify(["Vollmilch", "Apfel", "Roggenbrot"]))
    sections = names(catalog)
    assert {item: sections[m.section] for item, m in matches.items()} == {
        "Vollmilch": "Milchprodukte",
        "Apfel": "Obst",
        "Roggenbrot": "Backwaren",
    }


def test_typo_tolerance_at_a_lower_threshold(make_catalog):
    matches = by_item(Classifier(make_catalog(CATS), 70).classify(["Vollmilsch", "Apfle"]))
    assert matches["Vollmilsch"].product == "Vollmilch"
    assert matches["Apfle"].product == "Apfel"


def test_out_of_vocabulary_is_unmatched_but_scored(make_catalog):
    (match,) = Classifier(make_catalog(CATS)).classify(["Xylophon"])
    assert (match.product, match.section) == (None, None)
    assert 0 < match.score < 80


def test_threshold_is_inclusive(make_catalog):
    catalog = make_catalog(CATS)
    score = Classifier(catalog, 101).classify(["Vollmilsch"])[0].score
    assert Classifier(catalog, score).classify(["Vollmilsch"])[0].product == "Vollmilch"
    assert Classifier(catalog, score + 0.01).classify(["Vollmilsch"])[0].product is None


def test_empty_input(make_catalog):
    classifier = Classifier(make_catalog(CATS))
    assert classifier.classify([]) == []
    assert classifier.classify(["", "  ", "\n"]) == []


def test_items_are_stripped(make_catalog):
    (match,) = Classifier(make_catalog(CATS)).classify(["  Apfel\n"])
    assert match.item == "Apfel"


def test_empty_catalog_matches_nothing(make_catalog):
    assert Classifier(make_catalog({})).classify(["Apfel"]) == [Match("Apfel", None, None, 0.0)]


def test_score_and_display_form_is_the_key(make_catalog):
    match = Classifier(make_catalog(CATS)).classify(["äpfel"])[0]
    assert match.product == "Apfel"
    assert match.score == 100


def test_aliases_resolve_to_the_key(make_catalog):
    catalog = make_catalog(
        {
            "Backwaren": [["Süßstoff", "süßstofftabletten", "stevia"]],
            "Milchprodukte": [["Crème Fraîche", "cremefraiche"]],
        }
    )
    matches = by_item(
        Classifier(catalog).classify(
            ["süßstofftabletten", "stevia", "cremefraiche", "creme fraiche", "Crème Fraîche"]
        )
    )
    assert {item: m.product for item, m in matches.items()} == {
        "süßstofftabletten": "Süßstoff",
        "stevia": "Süßstoff",
        "cremefraiche": "Crème Fraîche",
        "creme fraiche": "Crème Fraîche",
        "Crème Fraîche": "Crème Fraîche",
    }


def test_tie_goes_to_the_key_closest_in_length_to_the_item(make_catalog):
    catalog = make_catalog(
        {"Soßen": [["Gehackte Tomaten"]], "Gemüse": [["Tomaten"]]},
    )
    assert Classifier(catalog).classify(["Tomaten"])[0].product == "Tomaten"
    assert Classifier(catalog).classify(["Gehackte Tomaten"])[0].product == "Gehackte Tomaten"


def test_tie_measures_the_key_not_the_matched_form(make_catalog):
    catalog = make_catalog(
        {"A": [["wort mit sehr langem schlüssel", "wort"]], "B": [["wort zwei"]]},
    )
    assert Classifier(catalog).classify(["wort"])[0].product == "wort zwei"


def test_remaining_ties_go_to_the_earlier_section_then_product(make_catalog):
    catalog = make_catalog({"A": [["wort a"], ["wort b"]], "B": [["wort c"]]})
    assert Classifier(catalog).classify(["wort"])[0].product == "wort a"
    catalog.save_product("wort d", [], catalog.sections[1].id)
    catalog.reorder_sections([s.id for s in reversed(catalog.sections)])
    assert Classifier(catalog).classify(["wort"])[0].product == "wort c"


def test_a_section_name_is_never_a_form(make_catalog):
    catalog = make_catalog({"Salz&Gewürze": [["Salz"]]})
    assert Classifier(catalog).classify(["Gewürze"])[0].product is None


def test_short_forms_do_not_match_inside_longer_words(make_catalog):
    catalog = make_catalog({"Alkohol": [["Gin"]], "Gemüse": [["Aubergine"]]})
    assert Classifier(catalog).classify(["Obergine"])[0].product == "Aubergine"


def test_squashed_comparison_catches_fragmented_input(make_catalog):
    catalog = make_catalog({"Delikatessen": [["Oliven"]]})
    assert Classifier(catalog).classify(["o-liven"])[0].product == "Oliven"


def test_candidates_are_ranked_per_product(make_catalog):
    catalog = make_catalog(CATS)
    ranked = Classifier(catalog).candidates("Vollmilch", 3)
    assert [m.product for m in ranked][:2] == ["Vollmilch", "Vollmilch h"]
    assert len({m.product for m in ranked}) == 3
    assert [m.score for m in ranked] == sorted((m.score for m in ranked), reverse=True)


def test_candidates_ignore_the_threshold(make_catalog):
    (candidate,) = Classifier(make_catalog(CATS)).candidates("Xylophon", 1)
    assert candidate.product is not None


def test_an_item_is_exact_when_it_equals_a_key_or_alias_after_normalising(make_catalog):
    classifier = Classifier(make_catalog(CATS))
    assert classifier.is_exact("Apfel", "Apfel")
    assert classifier.is_exact("äpfel", "Apfel")
    assert classifier.is_exact("  APFEL ", "Apfel")
    assert classifier.is_exact("vollmilch   h", "Vollmilch h")
    assert not classifier.is_exact("Apfell", "Apfel")
    assert not classifier.is_exact("Apfel", "Banane")


def test_a_match_is_close_call_only_just_above_the_threshold_and_never_when_exact(make_catalog):
    catalog = make_catalog(CATS)
    score = Classifier(catalog, 50).classify(["Apfell"])[0].score
    close = Classifier(catalog, score - 5)
    far = Classifier(catalog, score - 15)
    just_below = Classifier(catalog, score + 1)
    [match] = close.classify(["Apfell"])
    assert close.is_close_call(match)
    assert not far.is_close_call(far.classify(["Apfell"])[0])
    assert just_below.classify(["Apfell"])[0].product is None
    assert not just_below.is_close_call(just_below.classify(["Apfell"])[0])
    [exact] = close.classify(["äpfel"])
    assert exact.score == 100 and not Classifier(catalog, 95).is_close_call(exact)


def test_sharp_s_and_diacritics_fold_so_plain_spellings_are_exact(make_catalog):
    classifier = Classifier(make_catalog({"Alkohol": [["Weißwein"], ["Crème Fraîche"]]}))
    matches = classifier.classify(["Weisswein", "weisswein", "Creme Fraiche"])
    assert [(m.product, m.score) for m in matches] == [
        ("Weißwein", 100.0),
        ("Weißwein", 100.0),
        ("Crème Fraîche", 100.0),
    ]
    assert classifier.is_exact("Weisswein", "Weißwein")
