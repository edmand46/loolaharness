"""SPEC §7 — InventoryStore: base-unit storage, SKU-first-letter category, totals."""
import pytest

from inventory.errors import InventoryError
from inventory.store import InventoryStore


def make_store():
    store = InventoryStore()
    store.add("abc-1234", "Flour", 2, "kg", "$1.50")
    store.add("XYZ-0001", "Milk", 1.5, "l", "$0.99")
    store.add("ABD-0007", "Bolt", 10, "piece", "$0.05")
    return store


def test_store_stores_base_units_and_normalised_sku():
    store = make_store()
    flour = store.get("ABC-1234")
    assert flour["qty"] == 2000.0 and flour["unit"] == "g"
    assert flour["price_cents"] == 150
    milk = store.get("xyz-0001")
    assert milk["qty"] == 1500.0 and milk["unit"] == "ml"


def test_store_duplicate_sku_raises_inventory_error_dup():
    store = make_store()
    with pytest.raises(InventoryError) as info:
        store.add("ABC-1234", "Flour again", 1, "kg", "$1.00")
    assert info.value.code == "DUP"


def test_store_get_missing_raises_inventory_error_nf():
    with pytest.raises(InventoryError) as info:
        make_store().get("ZZZ-9999")
    assert info.value.code == "NF"


def test_store_add_still_raises_value_error_for_bad_sku_and_name():
    store = InventoryStore()
    with pytest.raises(ValueError):
        store.add("bad", "name", 1, "kg", "$1.00")
    with pytest.raises(ValueError):
        store.add("ABC-1234", "x<y", 1, "kg", "$1.00")


def test_store_total_value_in_cents_uses_multiply_money():
    store = make_store()
    # 2000 * 150 + 1500 * 99 + 10 * 5 = 300000 + 148500 + 50
    assert store.total_value() == 448550


def test_store_items_by_category_is_sku_first_letter():
    by_cat = make_store().items_by_category()
    assert by_cat == {"A": ["ABC-1234", "ABD-0007"], "X": ["XYZ-0001"]}
