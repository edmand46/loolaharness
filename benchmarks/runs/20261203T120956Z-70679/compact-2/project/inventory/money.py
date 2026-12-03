"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price(text):
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"price must start with '$': {text!r}")
    try:
        amount = Decimal(text[1:])
    except (InvalidOperation, ValueError):
        raise ValueError(f"invalid price: {text!r}")
    cents = (amount * 100).to_integral_value(rounding=ROUND_HALF_UP)
    return int(cents)


def multiply_money(cents, factor):
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents):
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return f"${sign}{dollars}.{remainder:02d}"
