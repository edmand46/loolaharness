"""Text report (SPEC §8)."""

from inventory.money import format_money
from inventory.sorting import sort_items
from inventory.units import format_quantity


def build_report(store):
    lines = [f"Inventory report: {len(store._items)} items"]
    entries = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
        }
        for sku, item in store._items.items()
    ]
    for entry in sort_items(entries):
        item = store._items[entry["sku"]]
        lines.append(
            f"{entry['sku']}  {entry['name']}  "
            f"{format_quantity((item['qty'], item['unit']))}  "
            f"{format_money(item['price_cents'])}"
        )
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
