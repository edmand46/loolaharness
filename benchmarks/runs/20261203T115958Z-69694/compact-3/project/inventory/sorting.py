"""Item ordering (SPEC §5)."""


def sort_items(items):
    """Return a new list sorted by category, name, then quantity descending."""
    return sorted(
        items,
        key=lambda item: (
            str(item["category"]).lower(),
            str(item["name"]).lower(),
            -item["qty"],
        ),
    )
