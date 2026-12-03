"""Quantity parsing and unit conversion (SPEC §2)."""

_MASS = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME = {"ml": 1, "l": 1000}
_PIECE = {"piece": 1}


def parse_quantity(text):
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("quantity must be '<int> <unit>'")
    value_text, unit = parts
    if not value_text.lstrip("-").isdigit():
        raise ValueError("quantity value must be an integer")
    if any(ch.isspace() for ch in unit):
        raise ValueError("quantity must be '<int> <unit>'")
    return int(value_text), unit


def to_base_units(quantity):
    value, unit = quantity
    if unit in _MASS:
        factor = _MASS[unit]
    elif unit in _VOLUME:
        factor = _VOLUME[unit]
    elif unit in _PIECE:
        factor = _PIECE[unit]
    else:
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value * factor)


def format_quantity(quantity):
    value, unit = quantity
    number = float(value)
    if number.is_integer():
        rendered = str(int(number))
    else:
        rendered = "%.1f" % number
    return "%s %s" % (rendered, unit)
