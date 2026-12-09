class AppError(Exception):
    """Base for domain errors raised by services and mapped to HTTP responses."""

    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class InvalidInputError(AppError):
    status_code = 422


class UpstreamError(AppError):
    """An external provider (e.g. an embeddings API) failed. Message is safe to show users."""

    status_code = 502
