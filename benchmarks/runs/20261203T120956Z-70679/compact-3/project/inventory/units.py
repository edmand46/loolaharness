"""Quantity parsing and unit conversion (SPEC §2)."""
import re

_MASS = {"g": 1.0, "kg": 1000.0, "t": 1_000_000.0}
_VOLUME = {"ml": 1.0, "l": 1000.0}
_PIECE = {"piece": 1.0}
_FACTORS = {}
_FACTORS.update(_MASS)
_FACTORS.update(_VOLUME)
_FACTORS.update(_PIECE)

_QUANTITY_RE = re.compile(r"^(\d+) (\S+)$")


def parse_quantity(text):
    match = _QUANTITY_RE.match(text) if isinstance(text, str) else None
    if match is None:
        raise ValueError("quantity must be '<int> <unit>' with exactly one space")
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    value, unit = quantity
    if unit not in _FACTORS:
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value) * _FACTORS[unit]


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        value = int(value)
    else:
        value = round(float(value), 1)
    return f"{value} {unit}"
