"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Build the multi-line inventory report for ``store``."""
    entries = []
    for sku, item in store._items.items():
        entries.append(
            {
                "sku": sku,
                "category": sku[0],
                "name": item["name"],
                "qty": item["qty"],
                "unit": item["unit"],
                "price_cents": item["price_cents"],
            }
        )
    ordered = sort_items(entries)
    lines = ["Inventory report: {} items".format(len(ordered))]
    for entry in ordered:
        lines.append(
            "{}  {}  {}  {}".format(
                entry["sku"],
                entry["name"],
                format_quantity((entry["qty"], entry["unit"])),
                format_money(entry["price_cents"]),
            )
        )
    lines.append("Total: {}".format(format_money(store.total_value())))
    return "\n".join(lines)
