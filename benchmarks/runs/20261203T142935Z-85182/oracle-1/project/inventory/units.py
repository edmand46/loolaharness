"""Quantity parsing and unit conversion (SPEC §2)."""

import re

_MASS = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME = {"ml": 1, "l": 1000}
_PIECE = {"piece": 1}

_TO_BASE = {}
for _factors in (_MASS, _VOLUME, _PIECE):
    _TO_BASE.update(_factors)


def parse_quantity(text):
    match = re.fullmatch(r"(-?\d+) (\S+)", text)
    if not match:
        raise ValueError(f"invalid quantity: {text!r}")
    return (int(match.group(1)), match.group(2))


def to_base_units(quantity):
    value, unit = quantity
    if unit not in _TO_BASE:
        raise ValueError(f"unknown unit: {unit!r}")
    return float(value * _TO_BASE[unit])


def format_quantity(quantity):
    value, unit = quantity
    if float(value) == int(value):
        formatted = str(int(value))
    else:
        formatted = f"{value:.1f}"
    return f"{formatted} {unit}"
