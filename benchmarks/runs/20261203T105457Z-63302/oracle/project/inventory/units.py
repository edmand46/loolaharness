"""Quantity parsing and unit conversion (SPEC §2)."""

import re

# Base unit per known unit, with the factor needed to reach that base unit.
_UNIT_FACTORS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}

_QUANTITY_RE = re.compile(r"^(-?\d+) (\S+)$")


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError(f"invalid quantity: {text!r}")
    match = _QUANTITY_RE.match(text)
    if not match:
        raise ValueError(f"invalid quantity: {text!r}")
    value, unit = int(match.group(1)), match.group(2)
    return (value, unit)


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the corresponding base unit."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}")
    if unit not in _UNIT_FACTORS:
        raise ValueError(f"unknown unit: {unit!r}")
    _base, factor = _UNIT_FACTORS[unit]
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    number = float(value)
    if number.is_integer():
        return f"{int(number)} {unit}"
    return f"{number:.1f} {unit}"
