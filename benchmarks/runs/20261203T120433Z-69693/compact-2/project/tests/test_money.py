"""SPEC §3 — money as integer cents, half-up rounding."""
import pytest

from inventory.money import format_money, multiply_money, parse_price


def test_money_parse_price_dollars_to_cents():
    assert parse_price("$12.50") == 1250
    assert parse_price("$0.05") == 5
    assert parse_price("$3") == 300


def test_money_parse_price_requires_dollar_sign():
    with pytest.raises(ValueError):
        parse_price("12.50")


def test_money_parse_price_negative_allowed():
    assert parse_price("$-1.00") == -100


def test_money_multiply_half_up_not_bankers():
    # 5 * 0.5 = 2.5 -> 3 (banker's rounding would give 2)
    assert multiply_money(5, 0.5) == 3
    assert multiply_money(1250, 1.005) == 1256
    assert multiply_money(3, 1.5) == 5  # 4.5 -> 5


def test_money_format_cents():
    assert format_money(1250) == "$12.50"
    assert format_money(5) == "$0.05"
    assert format_money(-100) == "$-1.00"
