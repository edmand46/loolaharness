"""Quantity parsing and unit conversion (SPEC §2)."""

_MASS_TO_G = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME_TO_ML = {"ml": 1, "l": 1000}
_FACTORS = {**_MASS_TO_G, **_VOLUME_TO_ML, "piece": 1}
_BASE_UNITS = {
    "g": "g",
    "kg": "g",
    "t": "g",
    "ml": "ml",
    "l": "ml",
    "piece": "piece",
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"``; exactly one literal space is required."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2:
        raise ValueError("quantity must be '<int> <unit>' with one space")
    value_text, unit = parts
    if not value_text or not unit:
        raise ValueError("quantity must be '<int> <unit>' with one space")
    try:
        value = int(value_text)
    except ValueError:
        raise ValueError("quantity value must be an integer") from None
    return value, unit


def to_base_units(quantity):
    """Convert ``(value, unit)`` to its base unit and return a float."""
    value, unit = quantity
    try:
        factor = _FACTORS[unit]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,)) from None
    return float(value) * factor


def format_quantity(quantity):
    """Format a quantity in its given unit, without converting it."""
    value, unit = quantity
    numeric = float(value)
    if numeric.is_integer():
        value_text = str(int(numeric))
    else:
        value_text = "%.1f" % numeric
    return "%s %s" % (value_text, unit)


def _base_unit(unit):
    """Return the base unit name for *unit* (internal helper)."""
    try:
        return _BASE_UNITS[unit]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,)) from None
