"""In-memory store (SPEC §7)."""
from .errors import InventoryError
from .money import parse_price, multiply_money
from .units import _base_unit, to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    """Dict-backed store keyed by normalised SKU, in base units."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        normalised_sku = validate_sku(sku)
        validated_name = validate_name(name)
        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        stored_qty = to_base_units((qty, unit))
        stored_unit = _base_unit(unit)
        price_cents = parse_price(price)
        self._items[normalised_sku] = {
            "name": validated_name,
            "qty": stored_qty,
            "unit": stored_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        normalised_sku = sku.strip().upper() if isinstance(sku, str) else sku
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return int(total)

    def items_by_category(self):
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        return {category: sorted(skus) for category, skus in categories.items()}

    def items(self):
        """Return ``(sku, item)`` pairs (used by the report)."""
        return list(self._items.items())
