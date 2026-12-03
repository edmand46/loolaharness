"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import to_base_units
from .validation import validate_name, validate_sku

_MASS_UNITS = {"g", "kg", "t"}
_VOLUME_UNITS = {"ml", "l"}


def _base_unit(unit):
    if unit in _MASS_UNITS:
        return "g"
    if unit in _VOLUME_UNITS:
        return "ml"
    return "piece"


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[normalised_sku] = {
            "name": normalised_name,
            "qty": base_qty,
            "unit": _base_unit(unit),
            "price_cents": price_cents,
        }

    def get(self, sku):
        try:
            normalised_sku = validate_sku(sku)
        except ValueError:
            raise InventoryError("not found", "NF")
        if normalised_sku not in self._items:
            raise InventoryError("not found", "NF")
        return self._items[normalised_sku]

    def total_value(self):
        total = 0
        for item in self._items.values():
            total += multiply_money(item["qty"], item["price_cents"])
        return total

    def items_by_category(self):
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        for skus in categories.values():
            skus.sort()
        return categories
