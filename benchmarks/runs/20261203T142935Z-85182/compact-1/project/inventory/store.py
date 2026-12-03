"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        stored_qty = to_base_units((qty, unit))
        stored_unit = base_unit(unit)
        price_cents = parse_price(price)
        self._items[normalised_sku] = {
            "name": normalised_name,
            "qty": stored_qty,
            "unit": stored_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        normalised_sku = validate_sku(sku)
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def all_items(self):
        return list(self._items.items())

    def total_value(self):
        return sum(
            multiply_money(item["qty"], item["price_cents"])
            for item in self._items.values()
        )

    def items_by_category(self):
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        for skus in categories.values():
            skus.sort()
        return categories
