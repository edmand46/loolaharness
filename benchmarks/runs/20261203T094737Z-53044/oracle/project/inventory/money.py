"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?)(\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    """Parse a dollar string such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    match = _PRICE_RE.match(text)
    if match is None:
        raise ValueError("invalid price: {!r}".format(text))
    sign, dollars, cents = match.groups()
    total = int(dollars) * 100 + int((cents or "0").ljust(2, "0"))
    return -total if sign else total


def multiply_money(cents, factor):
    """Multiply *cents* by *factor*, rounding half up to integer cents."""
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as a dollar string."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    magnitude = abs(cents)
    return "${}{}.{:02d}".format(sign, magnitude // 100, magnitude % 100)
