"""Service-level errors the runtime layer maps to HTTP statuses, and the single
process lock that makes this API the one writer of its DATA_PREFIX."""

import threading


class ServiceError(Exception):
    status = 500

    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


class NotFoundError(ServiceError):
    status = 404


class ConflictError(ServiceError):
    status = 409


class InvalidInputError(ServiceError):
    status = 400


class GuardrailError(ServiceError):
    """The generation outcome failed the guardrail gate."""

    status = 422


# Manifest writes, run record updates and release version allocation all run
# under this lock. It is per process: one API process owns a DATA_PREFIX
# (docs/RELIABILITY.md, "Single writer").
WRITE_LOCK = threading.RLock()
