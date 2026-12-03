"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Build the multi-line inventory report for ``store``."""
    items = [
        {
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
            "sku": sku,
            "unit": item["unit"],
            "price_cents": item["price_cents"],
        }
        for sku, item in store._items.items()
    ]
    ordered = sort_items(items)

    lines = [f"Inventory report: {len(ordered)} items"]
    for item in ordered:
        lines.append(
            f"{item['sku']}  {item['name']}  "
            f"{format_quantity((item['qty'], item['unit']))}  "
            f"{format_money(item['price_cents'])}"
        )
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
