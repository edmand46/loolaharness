"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import _base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        normalised_sku = validate_sku(sku)
        validated_name = validate_name(name)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        base_qty = to_base_units((qty, unit))
        base_unit = _base_unit(unit)
        price_cents = parse_price(price)
        self._items[normalised_sku] = {
            "name": validated_name,
            "qty": base_qty,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        key = sku.upper()
        try:
            return self._items[key]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return total

    def items_by_category(self):
        by_category = {}
        for sku in self._items:
            by_category.setdefault(sku[0], []).append(sku)
        for skus in by_category.values():
            skus.sort()
        return by_category
