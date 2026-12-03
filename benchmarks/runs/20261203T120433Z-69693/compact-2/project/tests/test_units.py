"""SPEC §2 — units. Each test names the SPEC fact it guards."""
import pytest

from inventory.units import format_quantity, parse_quantity, to_base_units


def test_units_parse_quantity_ok():
    assert parse_quantity("3 kg") == (3, "kg")
    assert parse_quantity("250 ml") == (250, "ml")


def test_units_parse_quantity_requires_exactly_one_space():
    with pytest.raises(ValueError):
        parse_quantity("3kg")
    with pytest.raises(ValueError):
        parse_quantity("kg")
    with pytest.raises(ValueError):
        parse_quantity("3  kg")


def test_units_to_base_mass_kg_to_g():
    assert to_base_units((3, "kg")) == 3000.0
    assert to_base_units((1, "g")) == 1.0
    assert to_base_units((2, "t")) == 2_000_000.0


def test_units_to_base_volume_l_to_ml():
    assert to_base_units((2, "l")) == 2000.0
    assert to_base_units((500, "ml")) == 500.0


def test_units_to_base_piece_is_its_own_base():
    assert to_base_units((7, "piece")) == 7.0


def test_units_to_base_unknown_unit_raises():
    with pytest.raises(ValueError):
        to_base_units((1, "lb"))


def test_units_format_no_decimals_for_integers():
    assert format_quantity((3, "kg")) == "3 kg"
    assert format_quantity((250, "ml")) == "250 ml"


def test_units_format_one_decimal_for_fraction():
    assert format_quantity((2.5, "l")) == "2.5 l"
    assert format_quantity((3000.0, "g")) == "3000 g"
