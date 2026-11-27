class ServiceError(Exception):
    """Base class for domain errors mapped to HTTP responses at the API layer."""


class SessionNotFound(ServiceError):
    """Unknown session, or one owned by someone else (indistinguishable on purpose)."""


class SessionInactive(ServiceError):
    """The session was restarted and no longer accepts submissions."""


class LevelNotFound(ServiceError):
    pass


class EmailTaken(ServiceError):
    pass


class TeamNotFound(ServiceError):
    pass


class TeamNameTaken(ServiceError):
    pass


class AlreadyInTeam(ServiceError):
    pass


class NotTeamAdmin(ServiceError):
    pass


class AuditNotAvailable(ServiceError):
    """The final audit needs all nine regular flags first."""


class AuditAlreadyAccepted(ServiceError):
    pass


class AuditAttemptsExhausted(ServiceError):
    pass


class SubmissionNotFound(ServiceError):
    pass
