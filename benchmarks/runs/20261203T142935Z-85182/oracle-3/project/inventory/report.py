"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Build the multi-line inventory report."""
    rows = []
    for sku, item in store.items():
        rows.append(
            {
                "category": sku[0],
                "name": item["name"],
                "qty": item["qty"],
                "sku": sku,
            }
        )
    ordered = sort_items(rows)

    lines = [f"Inventory report: {len(ordered)} items"]
    for row in ordered:
        item = store.get(row["sku"])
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
