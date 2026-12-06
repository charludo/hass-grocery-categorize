import pytest
import standin  # noqa: F401

from grocery_categorize.core.catalog import Catalog


@pytest.fixture
def make_catalog():
    def make(sections: dict[str, list[list[str]]], fallback: str = "Other") -> Catalog:
        catalog = Catalog.empty(fallback)
        for name, products in sections.items():
            section = catalog.add_section(name)
            for key, *aliases in products:
                catalog.save_product(key, aliases, section.id)
        return catalog

    return make
