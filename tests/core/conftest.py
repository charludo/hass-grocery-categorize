import pytest
import standin

from grocery_categorize.core.catalog import Catalog
from grocery_categorize.core.seed import ShippedData, merge

DE_JSON = standin.PACKAGE / "data" / "de.json"


@pytest.fixture(scope="session")
def shipped() -> ShippedData:
    return ShippedData.load(DE_JSON)


@pytest.fixture(scope="session")
def de_catalog(shipped) -> Catalog:
    catalog = Catalog.empty("Other")
    merge(catalog, shipped, None)
    return catalog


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
