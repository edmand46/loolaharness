"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Build the multi-line inventory report for ``store``."""
    lines = [f"Inventory report: {len(store._items)} items"]

    rows = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
            "unit": item["unit"],
            "price_cents": item["price_cents"],
        }
        for sku, item in store._items.items()
    ]

    for row in sort_items(rows):
        lines.append(
            f"{row['sku']}  {row['name']}  "
            f"{format_quantity((row['qty'], row['unit']))}  "
            f"{format_money(row['price_cents'])}"
        )

    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
