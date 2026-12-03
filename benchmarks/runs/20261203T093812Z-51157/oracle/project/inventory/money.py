"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    """Parse a dollar string such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    if _PRICE_RE.match(text) is None:
        raise ValueError("price must look like '$12.50'")
    cents = Decimal(text[1:]) * 100
    return int(cents)


def multiply_money(cents, factor):
    """Multiply integer cents by *factor*, rounding half up to whole cents."""
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"`` (negatives become ``"$-1.00"``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return "$%s%d.%02d" % (sign, absolute // 100, absolute % 100)
