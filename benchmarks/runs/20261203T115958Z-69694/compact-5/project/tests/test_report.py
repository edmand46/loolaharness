"""SPEC §8 — report format: two spaces, sorted, total line."""
from inventory.report import build_report
from inventory.store import InventoryStore


def test_report_header_lines_and_total():
    store = InventoryStore()
    store.add("abc-1234", "Flour", 2, "kg", "$1.50")
    store.add("XYZ-0001", "Milk", 1.5, "l", "$0.99")
    store.add("ABD-0007", "Bolt", 10, "piece", "$0.05")
    report = build_report(store)
    lines = report.splitlines()
    assert lines[0] == "Inventory report: 3 items"
    assert lines[-1] == "Total: $4485.50"
    assert len(lines) == 5


def test_report_line_format_two_spaces_and_conversions():
    store = InventoryStore()
    store.add("abc-1234", "Flour", 2, "kg", "$1.50")
    line = build_report(store).splitlines()[1]
    assert line == "ABC-1234  Flour  2000 g  $1.50"


def test_report_sorted_by_category_name_qty_desc():
    store = InventoryStore()
    store.add("BCC-0001", "zeta", 1, "piece", "$1.00")
    store.add("acc-0002", "Alpha", 5, "piece", "$1.00")   # same category+name, higher qty -> first
    store.add("ACC-0001", "Alpha", 1, "piece", "$1.00")
    lines = build_report(store).splitlines()[1:-1]
    assert [l.split("  ")[0] for l in lines] == ["ACC-0002", "ACC-0001", "BCC-0001"]
