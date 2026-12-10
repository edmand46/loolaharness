"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    """Keep inventory items keyed by their normalised SKU."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Validate and store one item, converting qty to base units."""
        normalised_sku = validate_sku(sku)
        validated_name = validate_name(name)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        base_qty = to_base_units((qty, unit))
        base = base_unit(unit)
        price_cents = parse_price(price)
        self._items[normalised_sku] = {
            "name": validated_name,
            "qty": base_qty,
            "unit": base,
            "price_cents": price_cents,
        }

    def get(self, sku):
        """Return the stored item for ``sku`` or raise ``InventoryError``."""
        normalised_sku = validate_sku(sku)
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        """Return the total value of all items in integer cents."""
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return total

    def items_by_category(self):
        """Return ``category -> sorted list of skus`` (category = first SKU letter)."""
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        for skus in categories.values():
            skus.sort()
        return categories
