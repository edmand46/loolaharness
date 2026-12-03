"""In-memory store (SPEC §7)."""
from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import to_base_units
from .validation import validate_name, validate_sku

_BASE_UNITS = {"g": "g", "kg": "g", "t": "g", "ml": "ml", "l": "ml", "piece": "piece"}


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        sku = validate_sku(sku)
        name = validate_name(name)
        if unit not in _BASE_UNITS:
            raise ValueError("unknown unit: %r" % (unit,))
        if sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[sku] = {
            "name": name,
            "qty": to_base_units((qty, unit)),
            "unit": _BASE_UNITS[unit],
            "price_cents": parse_price(price),
        }

    def get(self, sku):
        normalised = validate_sku(sku)
        try:
            return self._items[normalised]
        except KeyError:
            raise InventoryError("not found", "NF") from None

    def total_value(self):
        return sum(
            multiply_money(item["qty"], item["price_cents"])
            for item in self._items.values()
        )

    def items_by_category(self):
        result = {}
        for sku in self._items:
            result.setdefault(sku[0], []).append(sku)
        for skus in result.values():
            skus.sort()
        return result
