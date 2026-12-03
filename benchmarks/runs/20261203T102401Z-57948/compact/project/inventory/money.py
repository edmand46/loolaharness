"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price(text):
    """Parse a ``$``-prefixed price string into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must start with '$'")
    amount = text[1:]
    try:
        cents = Decimal(amount) * 100
    except InvalidOperation:
        raise ValueError("invalid price: {!r}".format(text))
    if not cents.is_finite() or cents != cents.to_integral_value():
        raise ValueError("price must be a whole number of cents")
    return int(cents)


def multiply_money(cents, factor):
    """Multiply cents by a factor, rounding halves up."""
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``$<dollars>.<cents>``."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return "${}{}.{:02d}".format(sign, absolute // 100, absolute % 100)
