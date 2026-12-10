"""Error types (SPEC §6)."""


class InventoryError(Exception):
    """Application error carrying a human message and a machine-readable code."""

    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def error_code(exc):
    """Return the code of an :class:`InventoryError`, else ``"UNKNOWN"``."""
    if isinstance(exc, InventoryError):
        return exc.code
    return "UNKNOWN"
