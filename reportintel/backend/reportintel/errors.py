class AppError(Exception):
    """An expected refusal. The message is shown to the customer, so it contains no internals."""

    status = 400

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.message = message
        if status:
            self.status = status


class NotAllowed(AppError):
    status = 403


class NotFound(AppError):
    status = 404


class TooMany(AppError):
    status = 429


class Unavailable(AppError):
    """An outside service did not answer. Never replaced by invented data."""

    status = 503
