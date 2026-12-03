"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    """Keeps items keyed by normalised SKU."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Validate and store an item in base units and integer cents."""
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)
        stored_unit = base_unit(unit)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[normalised_sku] = {
            "name": normalised_name,
            "qty": base_qty,
            "unit": stored_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        """Return the item for *sku*, or raise ``InventoryError("not found", "NF")``."""
        try:
            normalised_sku = sku.upper()
        except AttributeError:
            raise InventoryError("not found", "NF")
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        """Return the summed value of all items in integer cents."""
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return total

    def items_by_category(self):
        """Return ``category -> sorted list of skus`` (category = SKU first letter)."""
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        return {category: sorted(skus) for category, skus in categories.items()}
