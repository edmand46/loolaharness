"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    items = store._items
    lines = [f"Inventory report: {len(items)} items"]
    rows = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
        }
        for sku, item in items.items()
    ]
    for row in sort_items(rows):
        item = items[row["sku"]]
        lines.append(
            "  ".join(
                [
                    row["sku"],
                    item["name"],
                    format_quantity((item["qty"], item["unit"])),
                    format_money(item["price_cents"]),
                ]
            )
        )
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
