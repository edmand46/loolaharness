"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Build the multi-line inventory report for *store*."""
    items = store._items
    lines = ["Inventory report: {} items".format(len(items))]

    sortable = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
        }
        for sku, item in items.items()
    ]

    for entry in sort_items(sortable):
        item = items[entry["sku"]]
        lines.append(
            "{}  {}  {}  {}".format(
                entry["sku"],
                item["name"],
                format_quantity((item["qty"], item["unit"])),
                format_money(item["price_cents"]),
            )
        )

    lines.append("Total: {}".format(format_money(store.total_value())))
    return "\n".join(lines)
