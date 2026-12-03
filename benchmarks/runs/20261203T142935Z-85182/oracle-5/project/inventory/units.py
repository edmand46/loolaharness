"""Quantity parsing and unit conversion (SPEC §2)."""

import re

_PARSE_RE = re.compile(r"^(-?\d+) (\S+)$")

# factor to convert one of the unit into its base unit
_TO_BASE = {
    # mass, base unit: g
    "g": 1,
    "kg": 1000,
    "t": 1_000_000,
    # volume, base unit: ml
    "ml": 1,
    "l": 1000,
    # count, base unit: piece
    "piece": 1,
}

_BASE_UNIT = {
    "g": "g",
    "kg": "g",
    "t": "g",
    "ml": "ml",
    "l": "ml",
    "piece": "piece",
}


def _base_unit(unit):
    """Return the base unit for ``unit`` or raise ``ValueError``."""
    try:
        return _BASE_UNIT[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}")


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError(f"invalid quantity: {text!r}")
    match = _PARSE_RE.match(text)
    if match is None:
        raise ValueError(f"invalid quantity: {text!r}")
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    """Convert ``(value, unit)`` to a float in the base unit."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}")
    try:
        factor = _TO_BASE[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}")
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    if float(value).is_integer():
        return f"{int(value)} {unit}"
    return f"{value:.1f} {unit}"
