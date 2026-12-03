"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    items = store._items
    rows = [
        {
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
            "sku": sku,
            "unit": item["unit"],
            "price_cents": item["price_cents"],
        }
        for sku, item in items.items()
    ]
    lines = ["Inventory report: %d items" % len(rows)]
    for row in sort_items(rows):
        lines.append(
            "%s  %s  %s  %s"
            % (
                row["sku"],
                row["name"],
                format_quantity((row["qty"], row["unit"])),
                format_money(row["price_cents"]),
            )
        )
    lines.append("Total: %s" % format_money(store.total_value()))
    return "\n".join(lines)
