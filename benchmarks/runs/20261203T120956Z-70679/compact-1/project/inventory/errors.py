"""Error types (SPEC §6)."""


class InventoryError(Exception):
    """Domain error carrying a message and a short error code."""

    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def error_code(exc):
    """Return the InventoryError code, or 'UNKNOWN' for other exceptions."""
    if isinstance(exc, InventoryError):
        return exc.code
    return "UNKNOWN"
