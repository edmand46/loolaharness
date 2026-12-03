"""Quantity parsing and unit conversion (SPEC §2)."""

import re

_PARSE_RE = re.compile(r"^(-?\d+) ([A-Za-z]+)$")

_BASE_FACTORS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``.

    The string must contain exactly one space between the integer and the unit.
    """
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _PARSE_RE.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid quantity: {text!r}")
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    """Convert ``(value, unit)`` to its base-unit value as a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    try:
        _base_unit, factor = _BASE_FACTORS[unit]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}")
    try:
        return float(value) * factor
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity value: {value!r}")


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity value: {value!r}")
    if numeric.is_integer():
        return f"{int(numeric)} {unit}"
    return f"{numeric:.1f} {unit}"
