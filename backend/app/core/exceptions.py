"""Domain exceptions raised by services.

Services never raise HTTP types. Each channel maps these to its own output
(ARCHITECTURE.md §4.11): JSON for HTTP in app/api/errors.py, fixed text for WhatsApp.
Messages must be safe to show to a client: never include stock values or internals (BR-1).
"""


class DomainError(Exception):
    code = "domain_error"
    message = "The request could not be completed."

    def __init__(self, message: str | None = None, *, code: str | None = None) -> None:
        if message is not None:
            self.message = message
        if code is not None:
            self.code = code
        super().__init__(self.message)


class InvalidInputError(DomainError):
    code = "invalid_input"
    message = "The request is invalid."


class UnauthenticatedError(DomainError):
    code = "unauthenticated"
    message = "Authentication required."


class NotFoundError(DomainError):
    code = "not_found"
    message = "Not found."


class AccessDeniedError(DomainError):
    code = "access_denied"
    message = "Access denied."


class ConflictError(DomainError):
    code = "conflict"
    message = "The request conflicts with the current state."


class RateLimitedError(DomainError):
    code = "rate_limited"
    message = "Too many requests. Please try again later."
