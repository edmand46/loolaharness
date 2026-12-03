"""Quantity parsing and unit conversion (SPEC §2)."""

_BASE_FACTORS = {
    "g": 1,
    "kg": 1000,
    "t": 1_000_000,
    "ml": 1,
    "l": 1000,
    "piece": 1,
}


def parse_quantity(text):
    parts = text.split(" ")
    if len(parts) != 2:
        raise ValueError(f"invalid quantity: {text!r}")
    value_text, unit = parts
    return int(value_text), unit


def to_base_units(quantity):
    value, unit = quantity
    try:
        factor = _BASE_FACTORS[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}")
    return float(value * factor)


def format_quantity(quantity):
    value, unit = quantity
    number = float(value)
    if number.is_integer():
        formatted = str(int(number))
    else:
        formatted = f"{number:.1f}"
    return f"{formatted} {unit}"
