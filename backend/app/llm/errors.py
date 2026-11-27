from app.services.errors import ServiceError


class LLMNotConfigured(ServiceError):
    """No usable API key: the team has none, or the stored one cannot be decrypted."""


class LLMUnavailable(ServiceError):
    """The provider call failed. Only a coarse category is kept, never provider text."""

    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category
