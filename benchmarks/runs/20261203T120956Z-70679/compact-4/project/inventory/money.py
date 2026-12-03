"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    """Parse a dollar amount such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    match = _PRICE_RE.match(text)
    if match is None:
        raise ValueError("invalid price: %r" % (text,))
    dollars_text, fraction = match.groups()
    sign = -1 if dollars_text.startswith("-") else 1
    dollars = abs(int(dollars_text))
    fraction = (fraction or "") + "00"
    cents = dollars * 100 + int(fraction[:2])
    return sign * cents


def multiply_money(cents, factor):
    """Multiply integer *cents* by *factor*, rounding half up."""
    amount = Decimal(int(cents)) * Decimal(str(factor))
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"`` (negative sign follows ``$``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return "$%s%d.%02d" % (sign, dollars, remainder)
