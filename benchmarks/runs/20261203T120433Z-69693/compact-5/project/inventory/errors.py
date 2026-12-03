"""Error types (SPEC §6)."""


class InventoryError(Exception):
    """Application error carrying a stable machine-readable code."""

    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def error_code(exc):
    """Return an error's code, or ``"UNKNOWN"`` for other exceptions."""
    if isinstance(exc, InventoryError):
        return exc.code
    return "UNKNOWN"
