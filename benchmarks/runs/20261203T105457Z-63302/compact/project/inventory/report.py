"""Text report (SPEC §8)."""
from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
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

    lines = ["Inventory report: {} items".format(len(items))]
    for item in sort_items(items):
        lines.append(
            "{}  {}  {}  {}".format(
                item["sku"],
                item["name"],
                format_quantity((item["qty"], item["unit"])),
                format_money(item["price_cents"]),
            )
        )
    lines.append("Total: {}".format(format_money(store.total_value())))
    return "\n".join(lines)
