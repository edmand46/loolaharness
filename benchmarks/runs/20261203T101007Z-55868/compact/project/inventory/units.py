"""Quantity parsing and unit conversion (SPEC §2)."""

# unit -> (base unit, factor)
_UNITS = {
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
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError(f"invalid quantity: {text!r}")
    value_text, unit = parts
    try:
        value = int(value_text)
    except ValueError:
        raise ValueError(f"invalid quantity: {text!r}") from None
    return value, unit


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit and return a float."""
    value, unit = quantity
    if unit not in _UNITS:
        raise ValueError(f"unknown unit: {unit!r}")
    _base, factor = _UNITS[unit]
    return float(value * factor)


def base_unit(unit):
    """Return the base unit for ``unit`` (used by the store)."""
    if unit not in _UNITS:
        raise ValueError(f"unknown unit: {unit!r}")
    return _UNITS[unit][0]


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    if float(value).is_integer():
        value_text = str(int(value))
    else:
        value_text = f"{value:.1f}"
    return f"{value_text} {unit}"
