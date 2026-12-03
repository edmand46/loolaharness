"""In-memory store (SPEC §7)."""

from inventory.errors import InventoryError
from inventory.money import multiply_money, parse_price
from inventory.units import to_base_units
from inventory.validation import validate_name, validate_sku


class InventoryStore:
    def __init__(self):
        self._items = {}

    def add(self, sku, name, qty, unit, price):
        sku = validate_sku(sku)
        validate_name(name)
        if sku in self._items:
            raise InventoryError("duplicate sku", "DUP")
        self._items[sku] = {
            "name": name.strip(),
            "qty": to_base_units((qty, unit)),
            "unit": self._base_unit(unit),
            "price_cents": parse_price(price),
        }

    @staticmethod
    def _base_unit(unit):
        return {"kg": "g", "g": "g", "t": "g", "l": "ml", "ml": "ml", "piece": "piece"}[unit]

    def get(self, sku):
        sku = str(sku).upper()
        if sku not in self._items:
            raise InventoryError("not found", "NF")
        return self._items[sku]

    def total_value(self):
        return sum(multiply_money(int(i["qty"]), i["price_cents"]) for i in self._items.values())

    def items_by_category(self):
        out = {}
        for sku in sorted(self._items):
            out.setdefault(sku[0], []).append(sku)
        return out
