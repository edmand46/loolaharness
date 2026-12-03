"""Quantity parsing and unit conversion (SPEC §2)."""
import re

# unit -> (base unit, multiplier)
_BASE_UNITS = {
    "g": ("g", 1.0),
    "kg": ("g", 1000.0),
    "t": ("g", 1_000_000.0),
    "ml": ("ml", 1.0),
    "l": ("ml", 1000.0),
    "piece": ("piece", 1.0),
}

_QUANTITY_RE = re.compile(r"^(-?\d+) (\S+)$")


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` (exactly one space) into ``(int, unit)``."""
    match = _QUANTITY_RE.match(text) if isinstance(text, str) else None
    if not match:
        raise ValueError(f"invalid quantity: {text!r}")
    return int(match.group(1)), match.group(2)


def _base_unit(unit):
    """Return the base unit name for ``unit`` (internal helper)."""
    try:
        return _BASE_UNITS[unit][0]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}")


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit and return a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}")
    try:
        _, multiplier = _BASE_UNITS[unit]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}")
    return float(value) * multiplier


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    if float(value).is_integer():
        return f"{int(value)} {unit}"
    return f"{value:.1f} {unit}"
