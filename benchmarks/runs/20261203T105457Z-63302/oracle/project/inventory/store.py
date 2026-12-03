"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import to_base_units
from .validation import validate_name, validate_sku

_BASE_UNITS = {
    "g": "g",
    "kg": "g",
    "t": "g",
    "ml": "ml",
    "l": "ml",
    "piece": "piece",
}


class InventoryStore:
    """Dict-backed store of ``sku -> item`` with base-unit quantities."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Validate and store an item, converting qty and price."""
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        if unit not in _BASE_UNITS:
            raise ValueError(f"unknown unit: {unit!r}")
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[normalised_sku] = {
            "name": normalised_name,
            "qty": base_qty,
            "unit": _BASE_UNITS[unit],
            "price_cents": price_cents,
        }

    def get(self, sku):
        """Return the stored item for ``sku`` or raise ``InventoryError("NF")``."""
        normalised_sku = str(sku).strip().upper()
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        """Return the summed line value in integer cents."""
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return total

    def items_by_category(self):
        """Return ``category -> sorted skus`` where category is the SKU initial."""
        by_category = {}
        for sku in self._items:
            by_category.setdefault(sku[0], []).append(sku)
        for skus in by_category.values():
            skus.sort()
        return by_category
