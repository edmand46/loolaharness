"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    """Keep items keyed by normalised SKU, stored in base units."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Validate and add an item, raising ``ValueError`` on bad input."""
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        base = base_unit(unit)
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
        """Return the stored item for ``sku`` or raise ``InventoryError("NF")``."""
        normalised_sku = validate_sku(sku)
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF") from None

    def total_value(self):
        """Return the total value in integer cents."""
        return sum(
            multiply_money(item["qty"], item["price_cents"])
            for item in self._items.values()
        )

    def items_by_category(self):
        """Return category (first SKU letter) -> sorted list of SKUs."""
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        for skus in categories.values():
            skus.sort()
        return categories
