class PError(Exception):
    """Base class for PROTEUS domain errors."""


class InvalidCode(PError):
    """Wrong, rotated or unknown session code (always the same error, no hints)."""


class CodeLocked(PError):
    pass


class SessionFull(PError):
    pass


class NotInSession(PError):
    pass


class BudgetExhausted(PError):
    pass


class SessionClosed(PError):
    pass


class NameTaken(PError):
    pass


class NotEnoughPoints(PError):
    pass


class PurchaseLimit(PError):
    pass
