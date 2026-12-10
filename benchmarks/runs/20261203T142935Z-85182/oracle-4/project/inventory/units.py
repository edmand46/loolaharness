"""Quantity parsing and unit conversion (SPEC §2)."""

import re

# unit -> (base unit, factor to the base unit)
_UNITS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}

_QUANTITY_RE = re.compile(r"^(-?\d+) (\S+)$")


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` (exactly one space) into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError(f"invalid quantity: {text!r}")
    match = _QUANTITY_RE.match(text)
    if match is None:
        raise ValueError(f"invalid quantity: {text!r}")
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit as a ``float``."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}")
    if unit not in _UNITS:
        raise ValueError(f"unknown unit: {unit!r}")
    _, factor = _UNITS[unit]
    return float(value) * factor


def base_unit(unit):
    """Return the base unit for ``unit`` (internal helper)."""
    if unit not in _UNITS:
        raise ValueError(f"unknown unit: {unit!r}")
    return _UNITS[unit][0]


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting; decimals only if needed."""
    value, unit = quantity
    number = float(value)
    if number.is_integer():
        rendered = str(int(number))
    else:
        rendered = f"{number:.1f}"
    return f"{rendered} {unit}"
