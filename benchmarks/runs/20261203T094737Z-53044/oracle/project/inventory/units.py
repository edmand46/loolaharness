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

_QUANTITY_RE = re.compile(r"^(-?\d+) ([A-Za-z]+)$")


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` (exactly one space) into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.match(text)
    if match is None:
        raise ValueError("invalid quantity: {!r}".format(text))
    value, unit = match.groups()
    return int(value), unit


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit, returning a ``float``."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    try:
        factor, _base = _UNITS[unit]
    except (KeyError, TypeError):
        raise ValueError("unknown unit: {!r}".format(unit))
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    if float(value).is_integer():
        return "{} {}".format(int(value), unit)
    return "{:.1f} {}".format(value, unit)


def base_unit(unit):
    """Return the base unit for *unit*, raising ``ValueError`` if unknown."""
    try:
        return _UNITS[unit][1]
    except (KeyError, TypeError):
        raise ValueError("unknown unit: {!r}".format(unit))
