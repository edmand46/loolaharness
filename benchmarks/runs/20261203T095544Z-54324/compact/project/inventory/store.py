"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import to_base_units
from .validation import validate_name, validate_sku


class InventoryStore:
    """Keeps items keyed by normalised SKU, stored in base units."""

    def __init__(self):
        self.items = {}

    def add(self, sku, name, qty, unit, price):
        normalised_sku = validate_sku(sku)
        normalised_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)
        if normalised_sku in self.items:
            raise InventoryError("duplicate sku", "DUP")
        base_unit = unit
        if unit in ("g", "kg", "t"):
            base_unit = "g"
        elif unit in ("ml", "l"):
            base_unit = "ml"
        elif unit == "piece":
            base_unit = "piece"
        else:  # pragma: no cover - to_base_units already rejected it
            raise ValueError(f"unknown unit: {unit!r}")
        self.items[normalised_sku] = {
            "name": normalised_name,
            "qty": base_qty,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        try:
            normalised_sku = validate_sku(sku)
        except ValueError:
            raise InventoryError("not found", "NF") from None
        try:
            return self.items[normalised_sku]
        except KeyError:
            raise InventoryError("not found", "NF") from None

    def total_value(self):
        return sum(
            multiply_money(item["qty"], item["price_cents"])
            for item in self.items.values()
        )

    def items_by_category(self):
        by_category = {}
        for sku in self.items:
            by_category.setdefault(sku[0], []).append(sku)
        for skus in by_category.values():
            skus.sort()
        return by_category
