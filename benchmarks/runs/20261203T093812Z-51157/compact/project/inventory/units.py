"""Quantity parsing and unit conversion (SPEC §2)."""


# unit -> (multiplication factor to base, base unit)
_UNITS = {
    "g": (1, "g"),
    "kg": (1000, "g"),
    "t": (1_000_000, "g"),
    "ml": (1, "ml"),
    "l": (1000, "ml"),
    "piece": (1, "piece"),
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``."""
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("quantity must be '<int> <unit>' with exactly one space")
    try:
        value = int(parts[0])
    except (TypeError, ValueError):
        raise ValueError("quantity value must be an integer") from None
    return value, parts[1]


def to_base_units(quantity):
    """Convert ``(value, unit)`` to a float in the unit's base unit."""
    value, unit = quantity
    try:
        factor, _base = _UNITS[unit]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}") from None
    return float(value) * factor


def format_quantity(quantity):
    """Format a quantity without converting units."""
    value, unit = quantity
    if float(value).is_integer():
        value_text = str(int(value))
    else:
        value_text = f"{value:.1f}"
    return f"{value_text} {unit}"
