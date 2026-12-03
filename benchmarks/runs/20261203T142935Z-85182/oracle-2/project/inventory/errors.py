"""Error types (SPEC §6)."""


class InventoryError(Exception):
    """Domain error carrying a human-readable message and a stable code."""

    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def error_code(exc):
    """Return the error code for ``InventoryError``, else ``"UNKNOWN"``."""
    if isinstance(exc, InventoryError):
        return exc.code
    return "UNKNOWN"
