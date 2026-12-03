"""Error types (SPEC §6)."""


class InventoryError(Exception):
    """Domain error carrying a stable error code."""

    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def error_code(exc):
    """Return the code of an InventoryError, or ``"UNKNOWN"``."""
    if isinstance(exc, InventoryError):
        return exc.code
    return "UNKNOWN"
