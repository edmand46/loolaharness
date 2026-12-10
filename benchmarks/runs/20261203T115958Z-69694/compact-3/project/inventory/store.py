"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")

        base_unit = {
            "g": "g",
            "kg": "g",
            "t": "g",
            "ml": "ml",
            "l": "ml",
            "piece": "piece",
        }[unit]
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)

        self._items[normalised_sku] = {
            "name": normalised_name,
            "qty": base_qty,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        normalised_sku = validate_sku(sku)
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        total = 0
        for item in self._items.values():
            total += multiply_money(item["qty"], item["price_cents"])
        return total

    def items_by_category(self):
        categories = {}
        for sku in self._items:
            category = sku[0]
            categories.setdefault(category, []).append(sku)
        for skus in categories.values():
            skus.sort()
        return categories
