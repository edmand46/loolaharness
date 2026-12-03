"""Quantity parsing and unit conversion (SPEC §2)."""

import re

# Multipliers to convert each unit into its base unit.
_BASE_UNITS = {
    "g": "g",
    "kg": "g",
    "t": "g",
    "ml": "ml",
    "l": "ml",
    "piece": "piece",
}

_MULTIPLIERS = {
    "g": 1,
    "kg": 1000,
    "t": 1_000_000,
    "ml": 1,
    "l": 1000,
    "piece": 1,
}

_QUANTITY_RE = re.compile(r"^(-?\d+) (\S+)$")


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError(f"invalid quantity: {text!r}")
    match = _QUANTITY_RE.match(text)
    if match is None:
        raise ValueError(f"invalid quantity: {text!r}")
    value = int(match.group(1))
    unit = match.group(2)
    return (value, unit)


def _base_unit(unit):
    try:
        return _BASE_UNITS[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}")


def to_base_units(quantity):
    """Convert ``(value, unit)`` to a float in the unit's base units."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}")
    if unit not in _MULTIPLIERS:
        raise ValueError(f"unknown unit: {unit!r}")
    return float(value) * _MULTIPLIERS[unit]


def format_quantity(quantity):
    """Format ``(value, unit)`` without changing the unit."""
    value, unit = quantity
    if value == int(value):
        return f"{int(value)} {unit}"
    return f"{float(value):.1f} {unit}"
