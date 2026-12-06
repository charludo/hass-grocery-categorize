import pytest

from grocery_categorize.core.normalize import normalize


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Häagen-Dazs", "haagen dazs"),
        ("Ben & Jerry's", "ben jerry's"),
        ("Salz&Gewürze", "salz gewurze"),
        ("  Rotkohl   im\tGlas ", "rotkohl im glas"),
        ("E Apfel", "e apfel"),
        ("Weißwein", "weisswein"),
        ("Äpfel", "apfel"),
        ("Crème Fraîche", "creme fraiche"),
    ],
)
def test_normalize(text, expected):
    assert normalize(text) == expected
