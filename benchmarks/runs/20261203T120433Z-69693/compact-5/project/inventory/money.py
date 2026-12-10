"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^-?\d+(?:\.\d{1,2})?$")


def parse_price(text):
    """Parse a ``"$<amount>"`` string into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")

    body = text[1:]
    if not _PRICE_RE.fullmatch(body):
        raise ValueError(f"invalid price: {text!r}")

    try:
        cents = Decimal(body) * 100
    except InvalidOperation:
        raise ValueError(f"invalid price: {text!r}") from None
    return int(cents)


def multiply_money(cents, factor):
    """Multiply cents by a factor, rounding half up (not banker's)."""
    try:
        result = Decimal(cents) * Decimal(str(factor))
        rounded = result.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"invalid money multiplication: {cents!r} * {factor!r}") from None
    return int(rounded)


def format_money(cents):
    """Format integer cents using the ``$`` prefix."""
    sign = "-" if cents < 0 else ""
    amount = abs(int(cents))
    return f"${sign}{amount // 100}.{amount % 100:02d}"
