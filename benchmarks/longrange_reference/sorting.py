"""Item ordering (SPEC §5)."""


def sort_items(items):
    return sorted(items, key=lambda i: (i["category"].lower(), i["name"].lower(), -i["qty"]))
