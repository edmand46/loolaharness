"""In-memory store (SPEC §7)."""

from inventory.errors import InventoryError
from inventory.money import parse_price
from inventory.units import to_base_units
from inventory.validation import validate_name, validate_sku

_BASE_UNIT = {
    "g": "g", "kg": "g", "t": "g",
    "ml": "ml", "l": "ml",
    "piece": "piece",
}


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        sku = validate_sku(sku)
        name = validate_name(name)
        if sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        base_qty = to_base_units((qty, unit))
        base_unit = _BASE_UNIT[unit]
        price_cents = parse_price(price)
        self._items[sku] = {
            "name": name,
            "qty": base_qty,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        sku = validate_sku(sku)
        try:
            return self._items[sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        from inventory.money import multiply_money

        total = 0
        for item in self._items.values():
            total += multiply_money(item["qty"], item["price_cents"])
        return total

    def items_by_category(self):
        result = {}
        for sku in self._items:
            result.setdefault(sku[0], []).append(sku)
        for skus in result.values():
            skus.sort()
        return result
