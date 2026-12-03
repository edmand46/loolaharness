"""Item ordering (SPEC §5)."""


def sort_items(items):
    """Return a new list ordered by category, name (both case-insensitive), qty desc."""
    return sorted(
        items,
        key=lambda item: (
            item["category"].lower(),
            item["name"].lower(),
            -item["qty"],
        ),
    )
