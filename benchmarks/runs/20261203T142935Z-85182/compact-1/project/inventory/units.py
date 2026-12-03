"""Quantity parsing and unit conversion (SPEC §2)."""

import re

_FACTORS = {
    "g": 1,
    "kg": 1000,
    "t": 1_000_000,
    "ml": 1,
    "l": 1000,
    "piece": 1,
}

_BASE_UNITS = {
    "g": "g",
    "kg": "g",
    "t": "g",
    "ml": "ml",
    "l": "ml",
    "piece": "piece",
}

_QUANTITY_RE = re.compile(r"^(-?\d+) (\S+)$")


def parse_quantity(text):
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.match(text)
    if match is None:
        raise ValueError("invalid quantity: {!r}".format(text))
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    value, unit = quantity
    if unit not in _FACTORS:
        raise ValueError("unknown unit: {!r}".format(unit))
    return float(value) * _FACTORS[unit]


def base_unit(unit):
    """Return the base unit for ``unit`` (helper used by the store)."""
    if unit not in _BASE_UNITS:
        raise ValueError("unknown unit: {!r}".format(unit))
    return _BASE_UNITS[unit]


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        return "{} {}".format(int(value), unit)
    return "{:.1f} {}".format(value, unit)
