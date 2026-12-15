"""Generation runs and the per-clip lineage record (the manifest entry)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.types.base import ResponseModel
from app.types.model import EdgeThresholdPreset, GenerationPreset

SLUG_PATTERN = r"^[a-z0-9][a-z0-9-]{0,62}$"
RUN_ID_PATTERN = r"^\d{8}T\d{6}Z-[0-9a-f]{8}$"
MANIFEST_SCHEMA_VERSION = 1

RunStatus = Literal[
    "queued", "staging", "controls", "generating", "labeling", "complete", "failed"
]
ACTIVE_STATUSES: frozenset[str] = frozenset(
    {"queued", "staging", "controls", "generating", "labeling"}
)
GuardrailStatus = Literal["passed", "not-applicable-stub"]


class Variation(BaseModel):
    """One prompt and seed applied to every selected source clip."""

    prompt: str = Field(min_length=1, max_length=4000)
    negative_prompt: str | None = Field(
        default=None,
        max_length=4000,
        description="Omit to use the upstream default negative prompt.",
    )
    seed: int = Field(ge=0, le=2**31 - 1)


class CreateRunRequest(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    robot: str = Field(pattern=SLUG_PATTERN)
    session: str = Field(pattern=SLUG_PATTERN)
    source_keys: list[str] = Field(min_length=1, max_length=8)
    variations: list[Variation] = Field(min_length=1, max_length=4)


class ControlRef(BaseModel):
    """The control video the model was conditioned on."""

    type: Literal["edge"] = "edge"
    key: str
    sha256: str
    control_weight: float
    edge_threshold_preset: EdgeThresholdPreset
    run_key: str | None = Field(
        default=None, description="Original run key; set only in release manifests."
    )


class ManifestEntry(BaseModel):
    """Lineage for one generated clip: everything needed to trace it back."""

    schema_version: int = MANIFEST_SCHEMA_VERSION
    clip_id: str
    run_id: str
    source_key: str
    source_sha256: str
    source_license: str
    prompt: str
    negative_prompt: str
    seed: int
    controls: list[ControlRef]
    generator: str
    model: str
    model_revision: str
    code_repo: str
    code_commit: str
    model_license: str
    guidance: int
    num_steps: int
    resolution: str
    width: int
    height: int
    fps: float
    num_frames: int
    duration_s: float
    output_key: str
    output_sha256: str
    size_bytes: int
    synthetic: Literal[True] = True
    synthetic_label: Literal["synthetic"] = "synthetic"
    guardrail: GuardrailStatus
    generation_seconds: float
    container_tags: dict[str, str] = Field(
        default_factory=dict,
        description="Labels read back from the MP4 container after tagging.",
    )
    replay_of: str | None = Field(
        default=None, description="`<run_id>/<clip_id>` of the entry this one replays."
    )
    run_output_key: str | None = Field(
        default=None, description="Original run key; set only in release manifests."
    )
    created_at: datetime


class SourceClip(BaseModel):
    key: str
    sha256: str | None = None
    license: str | None = None


class ReplayComparison(BaseModel):
    """How a replayed clip compares with the entry it replays."""

    original: str = Field(description="`<run_id>/<clip_id>` of the original entry.")
    output_sha256_matches: bool = Field(
        description="True when the video streams are byte-identical (container tags excluded)."
    )
    mean_abs_pixel_diff: float = Field(
        description="Mean absolute difference over all decoded pixels, 0 to 255."
    )


class RunRecord(ResponseModel):
    run_id: str
    name: str
    status: RunStatus
    generator: str
    robot: str
    session: str
    sources: list[SourceClip]
    variations: list[Variation]
    preset: GenerationPreset
    entries: list[ManifestEntry] = Field(default_factory=list)
    error: str | None = None
    log_key: str
    replay_of: str | None = None
    replay_comparison: ReplayComparison | None = None
    released_as: str | None = Field(
        default=None, description="`<dataset>/v<N>` once the run is published."
    )
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    stage_started_at: datetime | None = Field(
        default=None, description="When the current status began; set on every stage change."
    )
    clips_total: int | None = Field(
        default=None, description="Clips this run generates (sources x variations), once known."
    )
    clips_started: int = Field(
        default=0, description="Clips the generator has started so far: clip i of clips_total."
    )


class RunSummary(ResponseModel):
    run_id: str
    name: str
    status: RunStatus
    generator: str
    clip_count: int
    created_at: datetime
    finished_at: datetime | None = None
    released_as: str | None = None


class DeleteRunResponse(ResponseModel):
    run_id: str
    deleted_keys: list[str]
