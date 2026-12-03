"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, ROUND_HALF_UP


def parse_price(text):
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    amount = text[1:]
    try:
        value = Decimal(amount)
    except Exception:
        raise ValueError(f"invalid price: {text!r}") from None
    cents = (value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def multiply_money(cents, factor):
    result = Decimal(str(cents)) * Decimal(str(factor))
    return int(result.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    sign = "-" if cents < 0 else ""
    total = abs(int(cents))
    return f"${sign}{total // 100}.{total % 100:02d}"
