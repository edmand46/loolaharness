"""Report generation (SPEC §8)."""
from inventory.money import format_money
from inventory.sorting import sort_items
from inventory.units import format_quantity


def build_report(store):
    rows = []
    for sku, item in store._items.items():
        rows.append({
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
            "sku": sku,
            "unit": item["unit"],
            "price_cents": item["price_cents"],
        })

    lines = ["Inventory report: %d items" % len(rows)]
    for item in sort_items(rows):
        lines.append("  ".join([
            item["sku"],
            item["name"],
            format_quantity((item["qty"], item["unit"])),
            format_money(item["price_cents"]),
        ]))
    lines.append("Total: %s" % format_money(store.total_value()))
    return "\n".join(lines)
