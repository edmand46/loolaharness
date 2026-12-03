"""Quantity parsing and unit conversion (SPEC §2)."""

import re

_QUANTITY_RE = re.compile(r"^(-?\d+) ([^ ]+)$")

# unit -> (base unit, multiplier)
_UNIT_TABLE = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid quantity: {text!r}")
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit as a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None

    try:
        _base, multiplier = _UNIT_TABLE[unit]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}") from None

    try:
        return float(value * multiplier)
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity value: {value!r}") from None


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None

    if value == int(value):
        value_text = str(int(value))
    else:
        value_text = f"{value:.1f}"
    return f"{value_text} {unit}"
