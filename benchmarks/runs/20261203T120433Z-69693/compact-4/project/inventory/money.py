"""Money parsing, arithmetic, and formatting in integer cents (SPEC section 3)."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


_PRICE_RE = re.compile(r"\$-?\d+(?:\.\d{1,2})?")


def parse_price(price):
    """Parse a dollar string such as ``"$12.50"`` into integer cents."""
    if not isinstance(price, str):
        raise ValueError("price must be a string")
    if _PRICE_RE.fullmatch(price) is None:
        raise ValueError("invalid price")

    try:
        amount = Decimal(price[1:])
        return int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("invalid price")


def multiply_money(cents, factor):
    """Multiply an integer cent amount by a factor, rounding half up."""
    try:
        result = Decimal(str(cents)) * Decimal(str(factor))
        return int(result.to_integral_value(rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("invalid money multiplication")


def format_money(cents):
    """Format integer cents as a dollar string, keeping the sign before ``$``."""
    try:
        cents = int(cents)
    except (TypeError, ValueError):
        raise ValueError("cents must be an integer")

    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"${sign}{absolute // 100}.{absolute % 100:02d}"
