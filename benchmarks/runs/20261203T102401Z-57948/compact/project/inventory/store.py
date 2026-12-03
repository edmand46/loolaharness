"""In-memory inventory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import to_base_units
from .validation import validate_name, validate_sku

# Map every supported unit to its base unit (SPEC §7).
_BASE_UNITS = {
    "g": "g",
    "kg": "g",
    "t": "g",
    "ml": "ml",
    "l": "ml",
    "piece": "piece",
}


class InventoryStore:
    """Holds items keyed by normalised SKU."""

    def __init__(self):
        self._items = {}

    @property
    def items(self):
        return self._items

    def add(self, sku, name, qty, unit, price):
        """Validate and add a new item."""
        normalised_sku = validate_sku(sku)
        clean_name = validate_name(name)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")

        base_qty = to_base_units((qty, unit))
        base_unit = _BASE_UNITS[unit]
        price_cents = parse_price(price)

        self._items[normalised_sku] = {
            "name": clean_name,
            "qty": base_qty,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        """Return the stored item for ``sku`` or raise an ``NF`` error."""
        try:
            normalised_sku = validate_sku(sku)
        except ValueError:
            raise InventoryError("not found", "NF")
        if normalised_sku not in self._items:
            raise InventoryError("not found", "NF")
        return self._items[normalised_sku]

    def remove(self, sku):
        """Remove an item or raise an ``NF`` error."""
        try:
            normalised_sku = validate_sku(sku)
        except ValueError:
            raise InventoryError("not found", "NF")
        if normalised_sku not in self._items:
            raise InventoryError("not found", "NF")
        del self._items[normalised_sku]

    def total_value(self):
        """Return the sum of quantity times unit price, in cents."""
        return sum(
            multiply_money(item["price_cents"], item["qty"])
            for item in self._items.values()
        )

    def items_by_category(self):
        """Map category letters (first SKU letter) to sorted SKU lists."""
        grouped = {}
        for sku in self._items:
            grouped.setdefault(sku[0], []).append(sku)
        return {
            category: sorted(skus)
            for category, skus in sorted(grouped.items())
        }
