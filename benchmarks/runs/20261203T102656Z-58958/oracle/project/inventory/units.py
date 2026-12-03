"""Quantity parsing and unit conversion (SPEC §2)."""

# unit -> (base unit, factor to base)
_UNITS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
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
    value, unit = quantity
    if unit not in _UNITS:
        raise ValueError(f"unknown unit: {unit!r}")
    _, factor = _UNITS[unit]
    return float(value) * factor


def base_unit(unit):
    """Return the base unit for ``unit`` (Helper for SPEC §7)."""
    if unit not in _UNITS:
        raise ValueError(f"unknown unit: {unit!r}")
    return _UNITS[unit][0]


def format_quantity(quantity):
    value, unit = quantity
    number = float(value)
    if number.is_integer():
        return f"{int(number)} {unit}"
    return f"{number:.1f} {unit}"
