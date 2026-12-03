"""Money in integer cents (SPEC §3)."""
from decimal import Decimal, ROUND_HALF_UP


def parse_price(text):
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must start with '$'")
    try:
        amount = Decimal(text[1:])
    except Exception:
        raise ValueError("invalid price: %r" % (text,))
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError("price must have at most two decimal places")
    return int(cents)


def multiply_money(cents, factor):
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return "$%s%d.%02d" % (sign, cents // 100, cents % 100)
