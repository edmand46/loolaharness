"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, ROUND_HALF_UP


def parse_price(text):
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must start with '$'")
    try:
        amount = Decimal(text[1:])
    except Exception:
        raise ValueError(f"invalid price: {text}") from None
    cents = (amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def multiply_money(cents, factor):
    result = Decimal(str(cents)) * Decimal(str(factor))
    return int(result.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"${sign}{absolute // 100}.{absolute % 100:02d}"
