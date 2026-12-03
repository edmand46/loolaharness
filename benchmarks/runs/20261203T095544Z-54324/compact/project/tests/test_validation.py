"""SPEC §4 — validation."""
import pytest

from inventory.validation import validate_name, validate_sku


def test_validation_sku_normalises_to_uppercase():
    assert validate_sku("abc-1234") == "ABC-1234"
    assert validate_sku("XYZ-9999") == "XYZ-9999"


def test_validation_sku_pattern():
    for bad in ("AB-1234", "ABCD-1234", "ABC-123", "ABC-12A4", "ABC_1234"):
        with pytest.raises(ValueError):
            validate_sku(bad)


def test_validation_name_length_bounds_3_to_40():
    assert validate_name("abc") == "abc"
    assert validate_name("a" * 40) == "a" * 40
    with pytest.raises(ValueError):
        validate_name("ab")
    with pytest.raises(ValueError):
        validate_name("a" * 41)


def test_validation_name_strips_and_rejects_special_chars():
    assert validate_name("  widget  ") == "widget"
    for bad in ("a<b", "a>b", "a&b"):
        with pytest.raises(ValueError):
            validate_name(bad)
