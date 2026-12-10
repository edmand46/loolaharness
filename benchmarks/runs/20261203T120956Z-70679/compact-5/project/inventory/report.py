"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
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

    lines = ["Inventory report: %d items" % len(entries)]
    for entry in sort_items(entries):
        lines.append(
            "%s  %s  %s  %s"
            % (
                entry["sku"],
                entry["name"],
                format_quantity((entry["qty"], entry["unit"])),
                format_money(entry["price_cents"]),
            )
        )
    lines.append("Total: %s" % format_money(store.total_value()))
    return "\n".join(lines)
