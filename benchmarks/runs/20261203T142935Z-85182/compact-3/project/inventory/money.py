"""Money in integer cents (SPEC §3)."""
import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^-?\d+(\.\d+)?$")


def parse_price(text):
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must start with '$'")
    body = text[1:]
    if not _PRICE_RE.match(body):
        raise ValueError("invalid price: %r" % (text,))
    cents = (Decimal(body) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def multiply_money(cents, factor):
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    sign = "-" if cents < 0 else ""
    amount = abs(int(cents))
    return f"${sign}{amount // 100}.{amount % 100:02d}"
