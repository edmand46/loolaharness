"""Error types (SPEC §6)."""


class InventoryError(Exception):
    """Application error carrying a machine-readable code."""

    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def error_code(exc):
    """Return the error's code, or ``"UNKNOWN"`` for non-inventory errors."""
    if isinstance(exc, InventoryError):
        return exc.code
    return "UNKNOWN"
