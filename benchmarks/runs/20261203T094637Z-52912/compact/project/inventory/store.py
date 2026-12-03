"""In-memory store (SPEC §7)."""
from inventory.errors import InventoryError
from inventory.money import multiply_money, parse_price
from inventory.units import _base_unit, to_base_units
from inventory.validation import validate_name, validate_sku


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        sku = validate_sku(sku)
        name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        base_unit = _base_unit(unit)
        price_cents = parse_price(price)
        if sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[sku] = {
            "name": name,
            "qty": base_qty,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        try:
            normalised = validate_sku(sku)
        except ValueError:
            raise InventoryError("not found", "NF")
        try:
            return self._items[normalised]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        return sum(
            multiply_money(item["price_cents"], item["qty"])
            for item in self._items.values()
        )

    def items_by_category(self):
        categories = {}
        for sku in sorted(self._items):
            categories.setdefault(sku[0], []).append(sku)
        return categories

    def items(self):
        """Return ``(sku, item)`` pairs in SKU order (helper for the report)."""
        return sorted(self._items.items())
