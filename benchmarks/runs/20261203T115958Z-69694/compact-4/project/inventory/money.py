"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, ROUND_HALF_UP


def parse_price(text):
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    body = text[1:]
    try:
        amount = Decimal(body)
    except Exception:
        raise ValueError(f"invalid price: {text!r}") from None
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"invalid price: {text!r}")
    return int(cents)


def multiply_money(cents, factor):
    return int(
        (Decimal(str(cents)) * Decimal(str(factor))).to_integral_value(
            rounding=ROUND_HALF_UP
        )
    )


def format_money(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"${sign}{cents // 100}.{cents % 100:02d}"
