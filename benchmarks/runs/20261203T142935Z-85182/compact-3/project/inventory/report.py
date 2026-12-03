"""Text report (SPEC §8)."""
from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    items = store._items
    entries = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
        }
        for sku, item in items.items()
    ]
    lines = ["Inventory report: %d items" % len(items)]
    for entry in sort_items(entries):
        item = items[entry["sku"]]
        lines.append(
            "%s  %s  %s  %s"
            % (
                entry["sku"],
                item["name"],
                format_quantity((item["qty"], item["unit"])),
                format_money(item["price_cents"]),
            )
        )
    lines.append("Total: %s" % format_money(store.total_value()))
    return "\n".join(lines)
