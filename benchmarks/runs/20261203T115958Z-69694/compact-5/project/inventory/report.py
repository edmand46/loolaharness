"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Build the multi-line inventory report."""
    items = []
    for sku, item in store._items.items():
        items.append(
            {
                "sku": sku,
                "category": sku[0],
                "name": item["name"],
                "qty": item["qty"],
                "unit": item["unit"],
                "price_cents": item["price_cents"],
            }
        )

    lines = [f"Inventory report: {len(items)} items"]
    for item in sort_items(items):
        lines.append(
            "  ".join(
                [
                    item["sku"],
                    item["name"],
                    format_quantity((item["qty"], item["unit"])),
                    format_money(item["price_cents"]),
                ]
            )
        )
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
