"""Map service errors to HTTP responses in one place."""

import logging
from collections.abc import Callable

from fastapi import HTTPException

from app.repo.object_store import StoreError
from app.service.errors import ServiceError

logger = logging.getLogger(__name__)


def call[T](fn: Callable[[], T]) -> T:
    """Run a service call; ServiceError keeps its status, storage errors become 502."""
    try:
        return fn()
    except ServiceError as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from None
    except StoreError as e:
        logger.warning("storage error: %s", e)
        raise HTTPException(status_code=502, detail="Storage request failed") from None
