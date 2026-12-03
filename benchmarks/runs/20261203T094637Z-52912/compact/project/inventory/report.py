"""Text report (SPEC §8)."""
from inventory.money import format_money
from inventory.sorting import sort_items
from inventory.units import format_quantity


def build_report(store):
    """Build the multi-line inventory report."""
    entries = [
        {
            "sku": sku,
            "category": sku[0],
            "name": item["name"],
            "qty": item["qty"],
        }
        for sku, item in store.items()
    ]
    lines = [f"Inventory report: {len(entries)} items"]
    for entry in sort_items(entries):
        item = store.get(entry["sku"])
        lines.append(
            f"{entry['sku']}  {item['name']}  "
            f"{format_quantity((item['qty'], item['unit']))}  "
            f"{format_money(item['price_cents'])}"
        )
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
