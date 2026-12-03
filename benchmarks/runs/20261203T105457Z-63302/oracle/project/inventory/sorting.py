"""Item ordering (SPEC §5)."""


def sort_items(items):
    """Sort by category, then name (both case-insensitive), then qty desc."""
    return sorted(
        items,
        key=lambda item: (
            str(item["category"]).lower(),
            str(item["name"]).lower(),
            -item["qty"],
        ),
    )
