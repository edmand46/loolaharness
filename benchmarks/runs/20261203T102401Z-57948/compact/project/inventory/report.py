"""Inventory report rendering (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Render the inventory report for ``store``."""
    entries = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
            "unit": item["unit"],
            "price_cents": item["price_cents"],
        }
        for sku, item in store.items.items()
    ]
    items = sort_items(entries)

    lines = ["Inventory report: {} items".format(len(items))]
    for item in items:
        lines.append(
            "{}  {}  {}  {}".format(
                item["sku"],
                item["name"],
                format_quantity((item["qty"], item["unit"])),
                format_money(item["price_cents"]),
            )
        )
    lines.append("Total: {}".format(format_money(store.total_value())))
    return "\n".join(lines)
