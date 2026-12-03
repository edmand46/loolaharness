"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import _base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    """Store inventory items keyed by normalised SKU, in base units."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        normalised_sku = validate_sku(sku)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        normalised_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        base_unit = _base_unit(unit)
        price_cents = parse_price(price)
        self._items[normalised_sku] = {
            "name": normalised_name,
            "qty": base_qty,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        normalised_sku = validate_sku(sku)
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF") from None

    def items(self):
        """Return ``(sku, item)`` pairs for all stored items."""
        return list(self._items.items())

    def total_value(self):
        """Return the total inventory value in integer cents."""
        return sum(
            multiply_money(item["price_cents"], item["qty"])
            for item in self._items.values()
        )

    def items_by_category(self):
        """Group SKUs by category (the SKU's first letter), sorting each list."""
        grouped = {}
        for sku in self._items:
            grouped.setdefault(sku[0], []).append(sku)
        for skus in grouped.values():
            skus.sort()
        return grouped
