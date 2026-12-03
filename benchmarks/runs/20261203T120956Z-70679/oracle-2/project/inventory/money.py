"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    """Parse a dollar string such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    match = _PRICE_RE.match(text)
    if match is None:
        raise ValueError("invalid price: {!r}".format(text))
    whole = int(match.group(1))
    fraction = match.group(2) or ""
    fraction = (fraction + "00")[:2]
    cents = whole * 100
    if whole < 0 or match.group(1).startswith("-"):
        # Keep the fractional part aligned with the sign.
        cents = -(abs(whole) * 100 + int(fraction))
    else:
        cents += int(fraction)
    return cents


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(int(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as a dollar string (sign follows ``$``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return "${}{}.{:02d}".format(sign, absolute // 100, absolute % 100)
