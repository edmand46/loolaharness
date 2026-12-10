"""SPEC §5 — sort: category asc, name asc (case-insensitive), qty desc."""
from inventory.sorting import sort_items


def test_sort_primary_category_then_name_then_qty_desc():
    items = [
        {"category": "tools", "name": "hammer", "qty": 3},
        {"category": "Tools", "name": "drill", "qty": 1},
        {"category": "tools", "name": "hammer", "qty": 9},
        {"category": "parts", "name": "bolt", "qty": 100},
    ]
    ordered = sort_items(items)
    assert [(i["category"], i["name"], i["qty"]) for i in ordered] == [
        ("parts", "bolt", 100),
        ("Tools", "drill", 1),
        ("tools", "hammer", 9),
        ("tools", "hammer", 3),
    ]


def test_sort_is_case_insensitive_on_names():
    items = [{"category": "a", "name": "zeta", "qty": 1},
             {"category": "a", "name": "Alpha", "qty": 1}]
    assert [i["name"] for i in sort_items(items)] == ["Alpha", "zeta"]


def test_sort_does_not_mutate_input():
    items = [{"category": "b", "name": "x", "qty": 1}, {"category": "a", "name": "y", "qty": 1}]
    sort_items(items)
    assert [i["category"] for i in items] == ["b", "a"]
