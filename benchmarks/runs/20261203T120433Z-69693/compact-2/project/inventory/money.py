"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price(text):
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must start with '$'")
    try:
        amount = Decimal(text[1:])
    except InvalidOperation:
        raise ValueError("invalid price: %r" % (text,))
    return int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))


def multiply_money(cents, factor):
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    return f"${sign}{cents // 100}.{cents % 100:02d}"
