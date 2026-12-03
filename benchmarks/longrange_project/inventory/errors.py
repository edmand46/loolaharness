"""Error types (SPEC §6)."""


class InventoryError(Exception):
    pass


def error_code(exc):
    raise NotImplementedError
