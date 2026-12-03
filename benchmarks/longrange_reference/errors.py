"""Error types (SPEC §6)."""


class InventoryError(Exception):
    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def error_code(exc):
    return exc.code if isinstance(exc, InventoryError) else "UNKNOWN"
