"""Money in integer cents (SPEC §3)."""
import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    match = _PRICE_RE.match(text) if isinstance(text, str) else None
    if match is None:
        raise ValueError("price must look like '$12.50'")
    dollars = int(match.group(1))
    fraction = (match.group(2) or "").ljust(2, "0")
    cents = dollars * 100
    if dollars < 0:
        cents -= int(fraction)
    else:
        cents += int(fraction)
    return cents


def multiply_money(cents, factor):
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    dollars, remainder = divmod(cents, 100)
    return f"${sign}{dollars}.{remainder:02d}"
