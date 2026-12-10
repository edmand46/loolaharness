"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?)(\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    """Parse a dollar string such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    match = _PRICE_RE.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid price: {text!r}")
    sign_text, dollars_text, cents_text = match.groups()
    cents = int(dollars_text) * 100
    if cents_text is not None:
        cents += int(cents_text.ljust(2, "0"))
    if sign_text:
        cents = -cents
    return cents


def multiply_money(cents, factor):
    """Multiply integer cents by a factor, rounding half up."""
    result = Decimal(str(cents)) * Decimal(str(factor))
    return int(result.to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as a dollar string."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"${sign}{absolute // 100}.{absolute % 100:02d}"
