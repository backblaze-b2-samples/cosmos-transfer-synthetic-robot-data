"""Immutable, versioned dataset releases."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.types.base import ResponseModel
from app.types.runs import SLUG_PATTERN, ManifestEntry


class PublishReleaseRequest(BaseModel):
    dataset: str = Field(pattern=SLUG_PATTERN)
    run_id: str


class ReleaseObject(BaseModel):
    key: str
    sha256: str
    size_bytes: int


class ReleaseSuccess(BaseModel):
    """Content of `_SUCCESS.json`, written last; covers every other object."""

    dataset: str
    version: int
    run_id: str
    created_at: datetime
    generator: str
    model: str
    model_revision: str
    attribution: str | None = Field(
        default=None,
        description='License attribution the released data carries: "Built on NVIDIA Cosmos" '
        "for Cosmos-generated releases, absent for stub releases.",
    )
    object_count: int
    objects: list[ReleaseObject]


class ReleaseRecord(ResponseModel):
    dataset: str
    version: int
    prefix: str
    success: ReleaseSuccess
    entries: list[ManifestEntry]


class ReleaseSummary(ResponseModel):
    dataset: str
    version: int
    prefix: str
    run_id: str | None = None
    object_count: int
    created_at: datetime | None = None
    complete: bool = Field(
        description="False when `_SUCCESS.json` is missing: the release never finished."
    )


class ChecksumMismatch(ResponseModel):
    key: str
    expected: str
    actual: str


class ReleaseVerification(ResponseModel):
    ok: bool
    checked: int
    mismatches: list[ChecksumMismatch]
    missing: list[str]
    unexpected: list[str]
