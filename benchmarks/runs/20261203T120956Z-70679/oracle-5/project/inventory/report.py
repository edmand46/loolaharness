"""Text report (SPEC §8)."""
from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Build the multi-line inventory report for ``store``."""
    entries = store.items()
    items = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
            "unit": item["unit"],
            "price_cents": item["price_cents"],
        }
        for sku, item in entries
    ]

    lines = ["Inventory report: %d items" % len(items)]
    for item in sort_items(items):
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
