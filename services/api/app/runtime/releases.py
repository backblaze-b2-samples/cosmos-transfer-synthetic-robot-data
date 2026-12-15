from fastapi import APIRouter

from app.runtime.http_errors import call
from app.service import releases
from app.types import (
    PublishReleaseRequest,
    ReleaseRecord,
    ReleaseSummary,
    ReleaseVerification,
)

router = APIRouter()


@router.post("/releases", response_model=ReleaseRecord, status_code=201)
def publish_release(req: PublishReleaseRequest):
    """Publish a complete run as the next immutable version of a dataset."""
    return call(lambda: releases.publish(req))


@router.get("/releases", response_model=list[ReleaseSummary])
def list_releases(dataset: str | None = None):
    return call(lambda: releases.list_releases(dataset))


@router.get("/releases/{dataset}/v{version}", response_model=ReleaseRecord)
def get_release(dataset: str, version: int):
    return call(lambda: releases.get_release(dataset, version))


@router.post("/releases/{dataset}/v{version}/verify", response_model=ReleaseVerification)
def verify_release(dataset: str, version: int):
    """Re-read every object in the release and compare it with `_SUCCESS.json`."""
    return call(lambda: releases.verify_release(dataset, version))
