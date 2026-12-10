"""Quantity parsing and unit conversion (SPEC §2)."""

import re

# Unit -> (base unit, multiplier) for every supported unit.
_UNIT_INFO = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}

_QUANTITY_RE = re.compile(r"(-?\d+) (\S+)")


def parse_quantity(text):
    """Parse an ``"<int> <unit>"`` string into ``(value, unit)``."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.fullmatch(text)
    if match is None:
        raise ValueError("quantity must be '<int> <unit>'")
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit, returning a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    try:
        _base, multiplier = _UNIT_INFO[unit]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}")
    try:
        return float(value) * multiplier
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity value: {value!r}")


def format_quantity(quantity):
    """Format ``(value, unit)`` without unit conversion."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity value: {value!r}")
    if numeric.is_integer():
        rendered = str(int(numeric))
    else:
        rendered = f"{numeric:.1f}"
    return f"{rendered} {unit}"
