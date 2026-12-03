"""In-memory inventory store (SPEC section 7)."""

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
    """A small in-memory inventory keyed by normalised SKU."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Add an item, storing quantity in its base unit."""
        normalized_sku = validate_sku(sku)
        valid_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)

        if normalized_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")

        self._items[normalized_sku] = {
            "name": valid_name,
            "qty": base_qty,
            "unit": _BASE_UNITS[unit],
            "price_cents": price_cents,
        }

    def get(self, sku):
        """Return the stored item for a SKU, or raise an InventoryError."""
        normalized_sku = validate_sku(sku)
        try:
            return self._items[normalized_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        """Return the total inventory value in integer cents."""
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return total

    def items_by_category(self):
        """Group normalised SKUs by the first letter of their SKU."""
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)

        for skus in categories.values():
            skus.sort()
        return categories
