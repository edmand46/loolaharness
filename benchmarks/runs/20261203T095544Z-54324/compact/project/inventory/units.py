"""Quantity parsing and unit conversion (SPEC §2)."""

import re

# unit -> (factor to base unit, base unit)
_UNITS = {
    "g": (1, "g"),
    "kg": (1000, "g"),
    "t": (1_000_000, "g"),
    "ml": (1, "ml"),
    "l": (1000, "ml"),
    "piece": (1, "piece"),
}

_QUANTITY_RE = re.compile(r"^(\d+) ([^ ]+)$")


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError(f"invalid quantity: {text!r}")
    match = _QUANTITY_RE.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid quantity: {text!r}")
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    """Convert a ``(value, unit)`` pair to its base unit as a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None
    if unit not in _UNITS:
        raise ValueError(f"unknown unit: {unit!r}")
    return float(value * _UNITS[unit][0])


def format_quantity(quantity):
    """Format a ``(value, unit)`` pair without converting units."""
    value, unit = quantity
    if float(value) == int(value):
        return f"{int(value)} {unit}"
    return f"{float(value):.1f} {unit}"
