"""Item ordering (SPEC §5)."""


def _sort_key(item):
    return (
        str(item["category"]).lower(),
        str(item["name"]).lower(),
        -item["qty"],
    )


def sort_items(items):
    """Return a new list sorted by category, name (both case-insensitive), qty desc."""
    return sorted(items, key=_sort_key)
