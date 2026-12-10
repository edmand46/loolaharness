"""Text report (SPEC §8)."""

from .money import format_money
from .sorting import sort_items
from .units import format_quantity


def build_report(store):
    """Build the multi-line inventory report for *store*."""
    records = []
    for sku, item in store.items():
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
    lines = ["Inventory report: %d items" % len(ordered)]
    for record in ordered:
        lines.append(
            "%s  %s  %s  %s"
            % (
                record["sku"],
                record["name"],
                format_quantity((record["qty"], record["unit"])),
                format_money(record["price_cents"]),
            )
        )
    lines.append("Total: %s" % format_money(store.total_value()))
    return "\n".join(lines)
