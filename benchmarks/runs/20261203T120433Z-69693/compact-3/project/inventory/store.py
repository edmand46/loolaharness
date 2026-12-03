"""In-memory store (SPEC §7)."""
from inventory.errors import InventoryError
from inventory.money import multiply_money, parse_price
from inventory.units import to_base_units
from inventory.validation import validate_name, validate_sku

_BASE_UNIT_FOR = {
    "g": "g",
    "kg": "g",
    "t": "g",
    "ml": "ml",
    "l": "ml",
    "piece": "piece",
}


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        sku = validate_sku(sku)
        name = validate_name(name)
        if unit not in _BASE_UNIT_FOR:
            raise ValueError("unknown unit: %r" % (unit,))
        base_qty = to_base_units((qty, unit))
        price_cents = parse_price(price)
        if sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[sku] = {
            "name": name,
            "qty": base_qty,
            "unit": _BASE_UNIT_FOR[unit],
            "price_cents": price_cents,
        }

    def get(self, sku):
        sku = validate_sku(sku)
        try:
            return self._items[sku]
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
