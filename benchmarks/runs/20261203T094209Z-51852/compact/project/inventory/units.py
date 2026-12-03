"""Quantity parsing and unit conversion (SPEC §2)."""

import re

_QUANTITY_RE = re.compile(r"^(-?\d+) (\S+)$")

# unit -> (base unit, factor)
_BASE_UNITS = {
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
    match = _QUANTITY_RE.match(text)
    if match is None:
        raise ValueError(f"invalid quantity: {text!r}")
    value, unit = match.groups()
    return int(value), unit


def _base_unit(unit):
    """Return the base unit for ``unit`` or raise ``ValueError``."""
    try:
        return _BASE_UNITS[unit][0]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}") from None


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit as a ``float``."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None
    try:
        _, factor = _BASE_UNITS[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}") from None
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` as ``"<value> <unit>"`` without converting."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None
    numeric = float(value)
    if numeric.is_integer():
        return f"{int(numeric)} {unit}"
    return f"{numeric:.1f} {unit}"
