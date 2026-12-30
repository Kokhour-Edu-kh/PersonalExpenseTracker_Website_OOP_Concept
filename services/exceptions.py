"""Custom domain exceptions for Finora's service layer.

Separating service errors from HTTP status codes keeps business logic reusable
outside Flask (for example, in CLI scripts or unit tests).
"""


class ServiceError(Exception):
    """Base class for expected business-logic errors."""


class ValidationError(ServiceError):
    """Raised when user input violates domain validation rules (HTTP 400)."""


class NotFoundError(ServiceError):
    """Raised when a requested record does not exist (HTTP 404)."""


class ConflictError(ServiceError):
    """Raised when an operation conflicts with existing data (HTTP 409)."""
