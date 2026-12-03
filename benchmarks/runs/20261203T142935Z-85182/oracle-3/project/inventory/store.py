"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    """A dict of ``sku -> item`` with base-unit quantities."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Validate and store an item, converting to base units."""
        sku = validate_sku(sku)
        name = validate_name(name)
        base = base_unit(unit)
        quantity = to_base_units((qty, unit))
        price_cents = parse_price(price)
        if sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[sku] = {
            "name": name,
            "qty": quantity,
            "unit": base,
            "price_cents": price_cents,
        }
        return self._items[sku]

    def get(self, sku):
        """Return the item for ``sku`` or raise ``InventoryError("not found", "NF")``."""
        try:
            normalised = validate_sku(sku)
        except ValueError:
            raise InventoryError("not found", "NF") from None
        try:
            return self._items[normalised]
        except KeyError:
            raise InventoryError("not found", "NF") from None

    def items(self):
        """Return a list of ``(sku, item)`` pairs."""
        return list(self._items.items())

    def total_value(self):
        """Total value in integer cents."""
        return sum(
            multiply_money(item["price_cents"], item["qty"])
            for item in self._items.values()
        )

    def items_by_category(self):
        """Map SKU first letter -> sorted list of SKUs."""
        grouped = {}
        for sku in self._items:
            grouped.setdefault(sku[0], []).append(sku)
        return {category: sorted(skus) for category, skus in grouped.items()}
