"""Item ordering (SPEC §5)."""


def sort_items(items):
    """Return a new list sorted by category, name (case-insensitive), qty desc."""
    return sorted(
        items,
        key=lambda item: (
            item["category"].lower(),
            item["name"].lower(),
            -item["qty"],
        ),
    )
