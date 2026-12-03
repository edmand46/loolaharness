"""Money in integer cents (SPEC §3)."""
from decimal import Decimal, ROUND_HALF_UP


def parse_price(text):
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must start with '$'")
    try:
        amount = Decimal(text[1:])
    except Exception:
        raise ValueError("invalid price: {!r}".format(text))
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError("price has sub-cent precision")
    return int(cents)


def multiply_money(cents, factor):
    result = Decimal(int(cents)) * Decimal(str(factor))
    return int(result.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return "${}{}.{:02d}".format(sign, dollars, remainder)
