"""Quantity parsing and unit conversion (SPEC §2)."""

_MASS = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME = {"ml": 1, "l": 1000}
_FACTORS = {**_MASS, **_VOLUME, "piece": 1}


def parse_quantity(text):
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("invalid quantity")
    value_text, unit = parts
    try:
        value = int(value_text)
    except ValueError:
        raise ValueError("invalid quantity")
    return value, unit


def to_base_units(quantity):
    value, unit = quantity
    try:
        factor = _FACTORS[unit]
    except KeyError:
        raise ValueError("unknown unit")
    return float(value * factor)


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        value = int(value)
        return f"{value} {unit}"
    return f"{value:.1f} {unit}"
