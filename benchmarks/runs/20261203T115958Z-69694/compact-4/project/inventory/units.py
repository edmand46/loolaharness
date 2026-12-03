"""Quantity parsing and unit conversion (SPEC §2)."""

# Conversion factor to the base unit, and the base unit name.
BASE_UNITS = {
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
    try:
        value = int(parts[0])
    except ValueError:
        raise ValueError(f"invalid quantity: {text!r}") from None
    return value, parts[1]


def to_base_units(quantity):
    value, unit = quantity
    try:
        base_unit, factor = BASE_UNITS[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}") from None
    return float(value * factor)


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        return f"{int(value)} {unit}"
    return f"{value:.1f} {unit}"
