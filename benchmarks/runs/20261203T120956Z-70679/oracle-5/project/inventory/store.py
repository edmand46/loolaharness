"""In-memory store (SPEC §7)."""
from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import _base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    """A dict-backed inventory keyed by normalised SKU."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Validate and store an item, converting to base units."""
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
        """Return the stored dict for ``sku`` or raise ``InventoryError``."""
        normalised_sku = validate_sku(sku)
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def items(self):
        """Return ``(sku, item)`` pairs for every stored item."""
        return list(self._items.items())

    def total_value(self):
        """Return the total value of all items in integer cents."""
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return total

    def items_by_category(self):
        """Return first-SKU-letter category to sorted list of SKUs."""
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        return {category: sorted(skus)
                for category, skus in sorted(categories.items())}
