"""Item ordering (SPEC §5)."""


def sort_items(items):
    return sorted(
        items,
        key=lambda item: (
            str(item["category"]).lower(),
            str(item["name"]).lower(),
            -item["qty"],
        ),
    )
