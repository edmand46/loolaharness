"""Error types (SPEC §6)."""


class InventoryError(Exception):
    """Error raised by the inventory store."""

    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def error_code(exc):
    """Return the inventory error code, or ``"UNKNOWN"`` for other errors."""
    if isinstance(exc, InventoryError):
        return exc.code
    return "UNKNOWN"
