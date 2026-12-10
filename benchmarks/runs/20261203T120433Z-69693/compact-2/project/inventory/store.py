"""Inventory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        sku = validate_sku(sku)
        name = validate_name(name)
        if sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[sku] = {
            "name": name,
            "qty": to_base_units((qty, unit)),
            "unit": base_unit(unit),
            "price_cents": parse_price(price),
        }

    def get(self, sku):
        normalised = sku.upper()
        try:
            return self._items[normalised]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        return sum(
            multiply_money(item["qty"], item["price_cents"])
            for item in self._items.values()
        )

    def items_by_category(self):
        by_category = {}
        for sku in self._items:
            by_category.setdefault(sku[0], []).append(sku)
        for skus in by_category.values():
            skus.sort()
        return by_category
