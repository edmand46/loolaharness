"""Quantity parsing and unit conversion (SPEC §2)."""
import re

_MASS = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME = {"ml": 1, "l": 1000}
_PIECE = {"piece": 1}

_BASE_UNITS = {
    "g": "g", "kg": "g", "t": "g",
    "ml": "ml", "l": "ml",
    "piece": "piece",
}

_QUANTITY_RE = re.compile(r"^-?\d+ \S+$")


def parse_quantity(text):
    """Parse '<int> <unit>' with exactly one space."""
    if not isinstance(text, str) or not _QUANTITY_RE.match(text):
        raise ValueError("invalid quantity: %r" % (text,))
    value_text, unit = text.split(" ")
    return int(value_text), unit


def to_base_units(quantity):
    """Convert a (value, unit) pair to its base unit as a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("invalid quantity: %r" % (quantity,))
    if unit in _MASS:
        factor = _MASS[unit]
    elif unit in _VOLUME:
        factor = _VOLUME[unit]
    elif unit in _PIECE:
        factor = _PIECE[unit]
    else:
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value) * factor


def base_unit(unit):
    """Return the base unit name for *unit*."""
    try:
        return _BASE_UNITS[unit]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,))


def format_quantity(quantity):
    """Format a (value, unit) pair without converting units."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("invalid quantity: %r" % (quantity,))
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, int):
        return "%d %s" % (value, unit)
    return "%.1f %s" % (value, unit)
