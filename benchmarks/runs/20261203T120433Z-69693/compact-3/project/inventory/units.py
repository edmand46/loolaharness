"""Quantity parsing and unit conversion (SPEC §2)."""

_BASE_UNITS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("quantity must be '<int> <unit>'")
    value_text, unit = parts
    try:
        value = int(value_text)
    except ValueError:
        raise ValueError("quantity value must be an integer")
    if unit not in _BASE_UNITS:
        raise ValueError("unknown unit: %r" % (unit,))
    return value, unit


def to_base_units(quantity):
    value, unit = quantity
    try:
        base_unit, factor = _BASE_UNITS[unit]
    except (KeyError, TypeError):
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value) * factor


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        value_text = str(int(value))
    else:
        value_text = "%.1f" % value
    return "%s %s" % (value_text, unit)
