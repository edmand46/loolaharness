"""In-memory store (SPEC §7)."""
from inventory.errors import InventoryError
from inventory.money import multiply_money, parse_price
from inventory.units import base_unit, to_base_units
from inventory.validation import validate_name, validate_sku


class InventoryStore:
    """In-memory inventory keyed by normalised SKU."""

    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        """Validate and add an item, storing quantity in base units."""
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        base_unit_name = base_unit(unit)
        price_cents = parse_price(price)

        if normalised_sku in self._items:
            raise InventoryError("duplicate sku", "DUP")

        item = {
            "name": normalised_name,
            "qty": base_qty,
            "unit": base_unit_name,
            "price_cents": price_cents,
        }
        self._items[normalised_sku] = item
        return item

    def get(self, sku):
        """Return the stored item for *sku* or raise InventoryError('NF')."""
        try:
            normalised_sku = validate_sku(sku)
        except ValueError:
            raise InventoryError("not found", "NF")
        try:
            return self._items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF")

    def total_value(self):
        """Return the total inventory value in integer cents."""
        total = 0
        for item in self._items.values():
            total += multiply_money(item["price_cents"], item["qty"])
        return total

    def items_by_category(self):
        """Return a dict of SKU first letter to sorted SKU lists."""
        categories = {}
        for sku in self._items:
            categories.setdefault(sku[0], []).append(sku)
        for skus in categories.values():
            skus.sort()
        return categories
