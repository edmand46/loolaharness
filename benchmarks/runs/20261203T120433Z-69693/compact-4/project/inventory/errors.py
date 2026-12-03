"""Inventory-specific exception types (SPEC section 6)."""


class InventoryError(Exception):
    """An inventory operation failure with a stable machine-readable code."""

    def __init__(self, message, code):
        self.message = message
        self.code = code
        super().__init__(message)


def error_code(exc):
    """Return an InventoryError's code, or ``"UNKNOWN"`` for other exceptions."""
    if isinstance(exc, InventoryError):
        return exc.code
    return "UNKNOWN"
