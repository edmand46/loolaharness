"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    items = store._items
    entries = [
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

    lines = [f"Inventory report: {len(items)} items"]
    for entry in sort_items(entries):
        lines.append(
            f"{entry['sku']}  {entry['name']}  "
            f"{format_quantity((entry['qty'], entry['unit']))}  "
            f"{format_money(entry['price_cents'])}"
        )
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
