"""Text report (SPEC §8)."""

from inventory.money import format_money
from inventory.sorting import sort_items
from inventory.units import format_quantity


def build_report(store):
    records = []
    for sku, item in store._items.items():
        records.append(
            {
                "sku": sku,
                "category": sku[0],
                "name": item["name"],
                "qty": item["qty"],
                "unit": item["unit"],
                "price_cents": item["price_cents"],
            }
        )
    ordered = sort_items(records)

    lines = [f"Inventory report: {len(records)} items"]
    for record in ordered:
        lines.append(
            "  ".join(
                [
                    record["sku"],
                    record["name"],
                    format_quantity((record["qty"], record["unit"])),
                    format_money(record["price_cents"]),
                ]
            )
        )
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
