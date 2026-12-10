"""In-memory store (SPEC §7)."""
from .errors import InventoryError
from .money import parse_price, multiply_money
from .units import to_base_units
from .validation import validate_sku, validate_name

_MASS = {"g", "kg", "t"}
_VOLUME = {"ml", "l"}


def _base_unit(unit):
    if unit in _MASS:
        return "g"
    if unit in _VOLUME:
        return "ml"
    return "piece"


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        normalised = validate_sku(sku)
        clean_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        base_unit = _base_unit(unit)
        price_cents = parse_price(price)
        if normalised in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[normalised] = {
            "name": clean_name,
            "qty": base_qty,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        normalised = validate_sku(sku)
        if normalised not in self._items:
            raise InventoryError("not found", "NF")
        return self._items[normalised]

    def total_value(self):
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return total

    def items_by_category(self):
        categories = {}
        for sku in sorted(self._items):
            categories.setdefault(sku[0], []).append(sku)
        return categories
