"""Text report (SPEC §8)."""
from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    entries = []
    for category, skus in store.items_by_category().items():
        for sku in skus:
            item = store.get(sku)
            entries.append(
                {
                    "category": category,
                    "name": item["name"],
                    "qty": item["qty"],
                    "sku": sku,
                    "unit": item["unit"],
                    "price_cents": item["price_cents"],
                }
            )

    ordered = sort_items(entries)
    lines = [f"Inventory report: {len(ordered)} items"]
    for entry in ordered:
        lines.append(
            "  ".join(
                [
                    entry["sku"],
                    entry["name"],
                    format_quantity((entry["qty"], entry["unit"])),
                    format_money(entry["price_cents"]),
                ]
            )
        )
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
