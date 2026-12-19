from fastapi import HTTPException


class AuthRbacError(HTTPException):
    """Base class. Being an HTTPException, FastAPI turns it into the response."""

    status_code = 400

    def __init__(self, detail: str) -> None:
        headers = {"WWW-Authenticate": "Bearer"} if self.status_code == 401 else None
        super().__init__(self.status_code, detail, headers)


class AuthenticationError(AuthRbacError):
    status_code = 401


class ForbiddenError(AuthRbacError):
    status_code = 403


class NotFoundError(AuthRbacError):
    status_code = 404


class DirectoryValidationError(AuthRbacError):
    status_code = 422


class SingleHolderError(AuthRbacError):
    status_code = 409


class LastCeoError(AuthRbacError):
    status_code = 409


class AccountLockedError(AuthRbacError):
    status_code = 429


class UsernameTakenError(AuthRbacError):
    status_code = 409
