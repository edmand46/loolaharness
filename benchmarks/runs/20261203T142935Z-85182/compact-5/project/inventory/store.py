"""In-memory store (SPEC §7)."""
from inventory.errors import InventoryError
from inventory.money import multiply_money, parse_price
from inventory.units import _base_unit, to_base_units
from inventory.validation import validate_name, validate_sku


class InventoryStore:
    """Dict-backed inventory keyed by normalised SKU."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        quantity = to_base_units((qty, unit))
        price_cents = parse_price(price)
        base_unit = _base_unit(unit)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[normalised_sku] = {
            "name": normalised_name,
            "qty": quantity,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        normalised_sku = sku.upper() if isinstance(sku, str) else sku
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return total

    def items_by_category(self):
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        return {category: sorted(skus) for category, skus in categories.items()}
