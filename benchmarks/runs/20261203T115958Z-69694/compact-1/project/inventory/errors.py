"""Error types (SPEC §6)."""


class InventoryError(Exception):
    """An inventory operation failed with a machine-readable code."""

    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def error_code(exc):
    """Return ``exc.code`` for an ``InventoryError``, else ``"UNKNOWN"``."""
    if isinstance(exc, InventoryError):
        return exc.code
    return "UNKNOWN"
