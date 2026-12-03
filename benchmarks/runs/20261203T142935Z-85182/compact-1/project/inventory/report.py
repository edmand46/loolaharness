"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    items = store.all_items()
    rows = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
            "unit": item["unit"],
            "price_cents": item["price_cents"],
        }
        for sku, item in items
    ]
    lines = ["Inventory report: {} items".format(len(items))]
    for row in sort_items(rows):
        lines.append(
            "{}  {}  {}  {}".format(
                row["sku"],
                row["name"],
                format_quantity((row["qty"], row["unit"])),
                format_money(row["price_cents"]),
            )
        )
    lines.append("Total: {}".format(format_money(store.total_value())))
    return "\n".join(lines)
