class ServiceError(Exception):
    """Base application service error."""


class ValidationError(ServiceError):
    """Raised when user input is invalid."""


class NotFoundError(ServiceError):
    """Raised when a requested resource does not exist."""
