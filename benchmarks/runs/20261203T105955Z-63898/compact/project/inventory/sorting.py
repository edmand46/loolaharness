"""Item ordering (SPEC §5)."""


def sort_items(items):
    """Return a new list sorted by category, name (both case-insensitive), qty desc."""
    return sorted(
        items,
        key=lambda item: (
            str(item["category"]).lower(),
            str(item["name"]).lower(),
            -item["qty"],
        ),
    )
