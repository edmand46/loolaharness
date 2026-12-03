"""Quantity parsing and unit conversion (SPEC §2)."""

_MASS = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME = {"ml": 1, "l": 1000}
_FACTORS = {**_MASS, **_VOLUME, "piece": 1}


def parse_quantity(text):
    parts = str(text).split(" ")
    if len(parts) != 2 or not parts[0].lstrip("-").isdigit():
        raise ValueError(f"invalid quantity: {text!r}")
    return (int(parts[0]), parts[1])


def to_base_units(quantity):
    value, unit = quantity
    if unit not in _FACTORS:
        raise ValueError(f"unknown unit: {unit!r}")
    return float(value * _FACTORS[unit])


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        return f"{int(value)} {unit}"
    return f"{value:.1f} {unit}"
