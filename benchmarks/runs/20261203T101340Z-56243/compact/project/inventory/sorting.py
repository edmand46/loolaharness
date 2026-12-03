"""Item ordering (SPEC §5)."""


def sort_items(items):
    return sorted(
        items,
        key=lambda item: (
            item["category"].lower(),
            item["name"].lower(),
            -item["qty"],
        ),
    )
