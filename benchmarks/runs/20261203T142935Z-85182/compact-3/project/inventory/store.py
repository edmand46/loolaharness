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
        base = base_unit(unit)
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[normalised_sku] = {
            "name": normalised_name,
            "qty": base_qty,
            "unit": base,
            "price_cents": price_cents,
        }

    def get(self, sku):
        try:
            normalised_sku = validate_sku(sku)
        except ValueError:
            raise InventoryError("not found", "NF")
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
        groups = {}
        for sku in self._items:
            groups.setdefault(sku[0], []).append(sku)
        return {category: sorted(skus) for category, skus in sorted(groups.items())}
