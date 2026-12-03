"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Build the multi-line inventory report for ``store``."""
    items = []
    for sku, data in store._items.items():
        items.append(
            {
                "category": sku[0],
                "name": data["name"],
                "qty": data["qty"],
                "sku": sku,
                "unit": data["unit"],
                "price_cents": data["price_cents"],
            }
        )

    ordered = sort_items(items)
    lines = [f"Inventory report: {len(ordered)} items"]
    for item in ordered:
        quantity = format_quantity((item["qty"], item["unit"]))
        price = format_money(item["price_cents"])
        lines.append(f"{item['sku']}  {item['name']}  {quantity}  {price}")
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
