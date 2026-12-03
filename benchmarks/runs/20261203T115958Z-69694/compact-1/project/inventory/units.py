"""Quantity parsing and unit conversion (SPEC §2)."""
import re

_QUANTITY_RE = re.compile(r"^(-?\d+) (\S+)$")

# unit -> (base unit, multiplier to base)
_BASE_UNITS = {
    "g": ("g", 1.0),
    "kg": ("g", 1000.0),
    "t": ("g", 1_000_000.0),
    "ml": ("ml", 1.0),
    "l": ("ml", 1000.0),
    "piece": ("piece", 1.0),
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid quantity: {text!r}")
    return int(match.group(1)), match.group(2)


def _base_unit_for(unit):
    try:
        return _BASE_UNITS[unit][0]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}") from None


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit as a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None
    try:
        _, factor = _BASE_UNITS[unit]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}") from None
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    number = float(value)
    if number.is_integer():
        return f"{int(number)} {unit}"
    return f"{number:.1f} {unit}"
