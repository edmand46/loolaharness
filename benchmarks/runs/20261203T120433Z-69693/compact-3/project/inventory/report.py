"""Text report (SPEC §8)."""
from inventory.money import format_money
from inventory.sorting import sort_items
from inventory.units import format_quantity


def build_report(store):
    items = store._items
    lines = ["Inventory report: %d items" % len(items)]
    rows = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
            "unit": item["unit"],
            "price_cents": item["price_cents"],
        }
        for sku, item in items.items()
    ]
    for row in sort_items(rows):
        lines.append(
            "%s  %s  %s  %s"
            % (
                row["sku"],
                row["name"],
                format_quantity((row["qty"], row["unit"])),
                format_money(row["price_cents"]),
            )
        )
    lines.append("Total: %s" % format_money(store.total_value()))
    return "\n".join(lines)
