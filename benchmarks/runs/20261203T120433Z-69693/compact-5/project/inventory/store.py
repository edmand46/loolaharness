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
    """A dict-backed inventory keyed by normalised SKU."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Validate and store an item using base units."""
        sku = validate_sku(sku)
        name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)

        if sku in self._items:
            raise InventoryError("duplicate sku", "DUP")

        self._items[sku] = {
            "name": name,
            "qty": base_qty,
            "unit": _BASE_UNITS[unit],
            "price_cents": price_cents,
        }

    def get(self, sku):
        """Return the stored item for ``sku``."""
        sku = validate_sku(sku)
        try:
            return self._items[sku]
        except KeyError:
            raise InventoryError("not found", "NF") from None

    def total_value(self):
        """Return the total value of all lines in integer cents."""
        return sum(
            multiply_money(item["price_cents"], item["qty"])
            for item in self._items.values()
        )

    def items_by_category(self):
        """Group SKUs by the first letter of the SKU, sorted within groups."""
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        return {category: sorted(skus) for category, skus in categories.items()}
