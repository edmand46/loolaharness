"""Money in integer cents (SPEC §3)."""
import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^(-?\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must be a string starting with '$'")
    match = _PRICE_RE.match(text[1:])
    if match is None:
        raise ValueError("invalid price: %r" % (text,))
    whole, fraction = match.group(1), match.group(2) or ""
    fraction = fraction.ljust(2, "0")
    sign = -1 if whole.startswith("-") else 1
    return sign * (abs(int(whole)) * 100 + int(fraction))


def multiply_money(cents, factor):
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    sign = "-" if cents < 0 else ""
    amount = abs(int(cents))
    return "$%s%d.%02d" % (sign, amount // 100, amount % 100)
