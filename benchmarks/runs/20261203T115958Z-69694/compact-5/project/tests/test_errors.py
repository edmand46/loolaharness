"""SPEC §6 — error types."""
from inventory.errors import InventoryError, error_code


def test_errors_inventory_error_stores_message_and_code():
    exc = InventoryError("not found", "NF")
    assert isinstance(exc, Exception)
    assert exc.message == "not found"
    assert exc.code == "NF"


def test_errors_error_code_unknown_for_plain_exception():
    assert error_code(ValueError("x")) == "UNKNOWN"
    assert error_code(InventoryError("m", "X")) == "X"
