"""Text report (SPEC §8)."""

from inventory.money import format_money
from inventory.sorting import sort_items
from inventory.units import format_quantity


def build_report(store):
    rows = []
    for category, skus in store.items_by_category().items():
        for sku in skus:
            item = store.get(sku)
            rows.append({"category": category, "name": item["name"], "qty": item["qty"],
                         "sku": sku, "item": item})
    rows = sort_items(rows)
    lines = [f"Inventory report: {len(rows)} items"]
    for row in rows:
        item = row["item"]
        lines.append(f"{row['sku']}  {item['name']}  "
                     f"{format_quantity((item['qty'], item['unit']))}  "
                     f"{format_money(item['price_cents'])}")
    lines.append(f"Total: {format_money(store.total_value())}")
    return "\n".join(lines)
