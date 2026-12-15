"""Map service errors to HTTP responses in one place."""

import logging
from collections.abc import Callable

from fastapi import HTTPException

from app.repo.object_store import StoreAccessDenied, StoreError
from app.service.errors import ServiceError

logger = logging.getLogger(__name__)


def call[T](fn: Callable[[], T]) -> T:
    """Run a service call; ServiceError keeps its status, storage errors become 502.

    A refused call (wrongly scoped application key) keeps its own message, which
    names the operation, the key prefix and the setup guide; any other storage
    error stays generic so raw boto text never reaches the browser."""
    try:
        return fn()
    except ServiceError as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from None
    except StoreAccessDenied as e:
        logger.warning("storage access denied: %s", e)
        raise HTTPException(status_code=502, detail=str(e)) from None
    except StoreError as e:
        logger.warning("storage error: %s", e)
        raise HTTPException(status_code=502, detail="Storage request failed") from None
