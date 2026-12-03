"""Text report (SPEC §8)."""
from inventory.money import format_money
from inventory.sorting import sort_items
from inventory.units import format_quantity


def build_report(store):
    """Build the multi-line inventory report for ``store``."""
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
    ordered = sort_items(items)
    lines = ["Inventory report: %d items" % len(ordered)]
    for item in ordered:
        lines.append(
            "%s  %s  %s  %s"
            % (
                item["sku"],
                item["name"],
                format_quantity((item["qty"], item["unit"])),
                format_money(item["price_cents"]),
            )
        )
    lines.append("Total: %s" % format_money(store.total_value()))
    return "\n".join(lines)
