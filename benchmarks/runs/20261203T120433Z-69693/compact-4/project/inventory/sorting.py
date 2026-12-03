"""Deterministic item sorting (SPEC section 5)."""


def sort_items(items):
    """Return a new list sorted by category, name, then descending quantity."""
    return sorted(
        items,
        key=lambda item: (
            item["category"].lower(),
            item["name"].lower(),
            -item["qty"],
        ),
    )
