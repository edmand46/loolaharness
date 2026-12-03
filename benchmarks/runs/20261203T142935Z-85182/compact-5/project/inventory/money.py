"""Money in integer cents (SPEC §3)."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price(text):
    """Parse a ``$``-prefixed price into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must start with '$'")
    try:
        amount = Decimal(text[1:])
        cents = amount * 100
    except (InvalidOperation, ValueError):
        raise ValueError("invalid price: %r" % (text,))
    integral = cents.to_integral_value()
    if cents != integral:
        raise ValueError("price has more than two decimal places: %r" % (text,))
    return int(integral)


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up to whole cents."""
    try:
        product = Decimal(str(cents)) * Decimal(str(factor))
        rounded = product.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        raise ValueError("invalid money multiplication")
    return int(rounded)


def format_money(cents):
    """Format integer cents as ``$X.YY`` (sign before the dollar sign)."""
    value = int(cents)
    sign = "-" if value < 0 else ""
    whole, fraction = divmod(abs(value), 100)
    return "$%s%d.%02d" % (sign, whole, fraction)
