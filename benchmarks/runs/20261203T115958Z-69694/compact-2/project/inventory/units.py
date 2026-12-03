"""Quantity parsing and unit conversion (SPEC §2)."""

import re

_MASS_BASE = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME_BASE = {"ml": 1, "l": 1000}
_PIECE_BASE = {"piece": 1}

_FACTORS = {}
_FACTORS.update(_MASS_BASE)
_FACTORS.update(_VOLUME_BASE)
_FACTORS.update(_PIECE_BASE)

_BASE_UNIT = {}
for _unit in _MASS_BASE:
    _BASE_UNIT[_unit] = "g"
for _unit in _VOLUME_BASE:
    _BASE_UNIT[_unit] = "ml"
for _unit in _PIECE_BASE:
    _BASE_UNIT[_unit] = "piece"

_QUANTITY_RE = re.compile(r"^(\d+) (\S+)$")


def parse_quantity(text):
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.fullmatch(text)
    if match is None:
        raise ValueError("invalid quantity format")
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    if unit not in _FACTORS:
        raise ValueError("unknown unit: {!r}".format(unit))
    return float(value) * _FACTORS[unit]


def format_quantity(quantity):
    value, unit = quantity
    numeric = float(value)
    if numeric.is_integer():
        formatted = str(int(numeric))
    else:
        formatted = "{:.1f}".format(numeric)
    return "{} {}".format(formatted, unit)
