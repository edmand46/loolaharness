"""Quantity parsing and unit conversion (SPEC §2)."""
import re

_QUANTITY_RE = re.compile(r"^(-?\d+) (\S+)$")

_TO_BASE = {
    "g": (1.0, "g"),
    "kg": (1000.0, "g"),
    "t": (1_000_000.0, "g"),
    "ml": (1.0, "ml"),
    "l": (1000.0, "ml"),
    "piece": (1.0, "piece"),
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` (exactly one space) into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.match(text)
    if match is None:
        raise ValueError("invalid quantity: %r" % (text,))
    return int(match.group(1)), match.group(2)


def _base_unit(unit):
    """Return the base unit name for ``unit`` or raise ``ValueError``."""
    try:
        return _TO_BASE[unit][1]
    except (KeyError, TypeError):
        raise ValueError("unknown unit: %r" % (unit,))


def to_base_units(quantity):
    """Convert ``(value, unit)`` to a float amount in the base unit."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    try:
        factor = _TO_BASE[unit][0]
    except (KeyError, TypeError):
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    if float(value) == int(value):
        rendered = str(int(value))
    else:
        rendered = "%.1f" % value
    return "%s %s" % (rendered, unit)
