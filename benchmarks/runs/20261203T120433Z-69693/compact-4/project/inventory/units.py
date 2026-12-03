"""Quantity parsing, conversion, and formatting (SPEC section 2)."""

import re


_QUANTITY_RE = re.compile(r"(-?\d+) ([^\s]+)")

_TO_BASE = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1000000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
    """Parse a string of the form ``"<int> <unit>"``."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.fullmatch(text)
    if match is None:
        raise ValueError("invalid quantity")
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    """Convert ``(value, unit)`` to its base unit and return a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("invalid quantity")

    if unit not in _TO_BASE:
        raise ValueError("unknown unit")

    try:
        return float(value) * _TO_BASE[unit][1]
    except (TypeError, ValueError):
        raise ValueError("invalid quantity value")


def format_quantity(quantity):
    """Format ``(value, unit)`` as an integer or one-decimal quantity."""
    try:
        value, unit = quantity
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("invalid quantity")

    if number.is_integer():
        number_text = str(int(number))
    else:
        number_text = f"{number:.1f}"
    return f"{number_text} {unit}"
