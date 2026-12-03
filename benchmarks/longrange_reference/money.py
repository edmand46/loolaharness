"""Money in integer cents (SPEC §3)."""

from decimal import ROUND_HALF_UP, Decimal


def parse_price(text):
    s = str(text)
    if not s.startswith("$"):
        raise ValueError(f"price must start with $: {text!r}")
    try:
        cents = round(float(s[1:]) * 100)
    except ValueError as exc:
        raise ValueError(f"invalid price: {text!r}") from exc
    return int(cents)


def multiply_money(cents, factor):
    return int((Decimal(cents) * Decimal(str(factor))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"${sign}{cents // 100}.{cents % 100:02d}"
