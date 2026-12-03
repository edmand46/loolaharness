"""Quantity parsing and unit conversion (SPEC §2)."""

# unit -> (base unit, factor to the base unit)
_UNITS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(value, unit)``."""
    if not isinstance(text, str):
        raise ValueError(f"invalid quantity: {text!r}")
    parts = text.split(" ")
    if len(parts) != 2:
        raise ValueError(f"invalid quantity: {text!r}")
    value_text, unit = parts
    if not unit:
        raise ValueError(f"invalid quantity: {text!r}")
    try:
        value = int(value_text)
    except ValueError:
        raise ValueError(f"invalid quantity: {text!r}") from None
    return (value, unit)


def base_unit(unit):
    """Return the base unit for ``unit``; raises ``ValueError`` if unknown."""
    try:
        return _UNITS[unit][0]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}") from None


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit, returning a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None
    try:
        base, factor = _UNITS[unit]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}") from None
    try:
        return float(value) * factor
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None


def format_quantity(quantity):
    """Render ``(value, unit)`` as ``"<value> <unit>"`` without conversion."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"invalid quantity: {quantity!r}") from None
    if number.is_integer():
        text = str(int(number))
    else:
        text = f"{number:.1f}"
    return f"{text} {unit}"
