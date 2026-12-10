"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?)(\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    match = _PRICE_RE.fullmatch(text)
    if match is None:
        raise ValueError("invalid price format")
    sign = -1 if match.group(1) else 1
    dollars = int(match.group(2))
    fraction = (match.group(3) or "").ljust(2, "0")
    return sign * (dollars * 100 + int(fraction))


def multiply_money(cents, factor):
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents):
    sign = "-" if cents < 0 else ""
    absolute = abs(int(cents))
    return "${}{}.{:02d}".format(sign, absolute // 100, absolute % 100)
