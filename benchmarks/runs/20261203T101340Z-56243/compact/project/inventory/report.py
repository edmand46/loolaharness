"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    records = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
            "unit": item["unit"],
            "price_cents": item["price_cents"],
        }
        for sku, item in store._items.items()
    ]
    lines = ["Inventory report: {} items".format(len(records))]
    for record in sort_items(records):
        lines.append(
            "{}  {}  {}  {}".format(
                record["sku"],
                record["name"],
                format_quantity((record["qty"], record["unit"])),
                format_money(record["price_cents"]),
            )
        )
    lines.append("Total: {}".format(format_money(store.total_value())))
    return "\n".join(lines)
