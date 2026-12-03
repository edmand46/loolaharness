"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import _UNITS, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    """An in-memory inventory keyed by normalised SKU."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Validate and add a new item, storing quantity in base units."""
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)

        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")

        self._items[normalised_sku] = {
            "name": normalised_name,
            "qty": base_qty,
            "unit": _UNITS[unit][1],
            "price_cents": price_cents,
        }

    def get(self, sku):
        """Return the stored item for a SKU or raise a not-found error."""
        normalised_sku = validate_sku(sku)
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF") from None

    def total_value(self):
        """Return the inventory value in integer cents."""
        return sum(
            multiply_money(item["price_cents"], item["qty"])
            for item in self._items.values()
        )

    def items_by_category(self):
        """Group SKUs by the first letter of their SKU."""
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        for skus in categories.values():
            skus.sort()
        return categories
