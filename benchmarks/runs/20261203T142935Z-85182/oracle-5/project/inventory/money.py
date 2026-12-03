"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$-?\d+(?:\.\d+)?$")
_ONE = Decimal(1)


def parse_price(text):
    """Parse a ``$``-prefixed price into integer cents."""
    if not isinstance(text, str) or _PRICE_RE.match(text) is None:
        raise ValueError(f"invalid price: {text!r}")
    try:
        amount = Decimal(text[1:]) * 100
    except InvalidOperation:
        raise ValueError(f"invalid price: {text!r}")
    return int(amount.quantize(_ONE, rounding=ROUND_HALF_UP))


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    result = Decimal(cents) * Decimal(str(factor))
    return int(result.quantize(_ONE, rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``$12.50`` (negatives as ``$-1.00``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    return f"${sign}{whole}.{fraction:02d}"
