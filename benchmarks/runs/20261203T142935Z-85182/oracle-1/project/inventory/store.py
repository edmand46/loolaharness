"""In-memory store (SPEC §7)."""

from .errors import InventoryError
from .money import multiply_money, parse_price
from .units import to_base_units
from .validation import validate_name, validate_sku

_BASE_UNIT = {
    "g": "g",
    "kg": "g",
    "t": "g",
    "ml": "ml",
    "l": "ml",
    "piece": "piece",
}


class InventoryStore:
    def __init__(self):
        self.items = {}

    def add(self, sku, name, qty, unit, price):
        normalised = validate_sku(sku)
        clean_name = validate_name(name)
        base_qty = to_base_units((qty, unit))
        base_unit = _BASE_UNIT[unit]
        price_cents = parse_price(price)
        if normalised in self.items:
            raise InventoryError("duplicate sku", "DUP")
        self.items[normalised] = {
            "name": clean_name,
            "qty": base_qty,
            "unit": base_unit,
            "price_cents": price_cents,
        }

    def get(self, sku):
        normalised = validate_sku(sku)
        if normalised not in self.items:
            raise InventoryError("not found", "NF")
        return self.items[normalised]

    def total_value(self):
        return sum(
            multiply_money(item["price_cents"], item["qty"])
            for item in self.items.values()
        )

    def items_by_category(self):
        categories = {}
        for sku in self.items:
            categories.setdefault(sku[0], []).append(sku)
        return {category: sorted(skus) for category, skus in sorted(categories.items())}
