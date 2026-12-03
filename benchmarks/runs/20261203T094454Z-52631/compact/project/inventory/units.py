"""Units and quantities (SPEC §2)."""
import re

# unit -> (base unit, factor)
_UNITS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}

_QUANTITY_RE = re.compile(r"^(\d+) ([A-Za-z]+)$")


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` with exactly one space."""
    match = _QUANTITY_RE.match(text) if isinstance(text, str) else None
    if not match:
        raise ValueError("invalid quantity: %r" % (text,))
    value = int(match.group(1))
    unit = match.group(2)
    if unit not in _UNITS:
        raise ValueError("unknown unit: %r" % (unit,))
    return value, unit


def _base_unit(unit):
    """Return the base unit for *unit*, raising ``ValueError`` if unknown."""
    try:
        return _UNITS[unit][0]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,))


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit as a float."""
    value, unit = quantity
    try:
        _, factor = _UNITS[unit]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)``; no decimals for integers, one otherwise."""
    value, unit = quantity
    if float(value).is_integer():
        rendered = str(int(value))
    else:
        rendered = "%.1f" % value
    return "%s %s" % (rendered, unit)
