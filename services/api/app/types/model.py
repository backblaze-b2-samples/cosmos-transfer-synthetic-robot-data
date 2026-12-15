"""Models describing the generator: pinned components, the fixed preset, and
the capture clips a run reads from."""

from typing import Literal

from pydantic import BaseModel, Field

from app.types.base import ResponseModel

EdgeThresholdPreset = Literal["very_low", "low", "medium", "high", "very_high"]
GeneratorKind = Literal["cosmos", "stub"]


class PinnedComponent(ResponseModel):
    """One upstream artifact the generator depends on, at an exact revision."""

    name: str
    repo: str = Field(description="Hugging Face repo id or code repository URL.")
    revision: str = Field(description="40-hex commit SHA the component is pinned to.")
    license: str
    role: str


class EdgeControlPreset(BaseModel):
    """Canny edge control settings, fixed for every run."""

    control_weight: float = 1.0
    preset_edge_threshold: EdgeThresholdPreset = "medium"
    t_lower: int = Field(description="Canny lower threshold for the preset.")
    t_upper: int = Field(description="Canny upper threshold for the preset.")


class GenerationPreset(BaseModel):
    """The trial generation settings every run uses (read-only in the UI)."""

    guidance: int = 3
    num_steps: int = 35
    resolution: str = "720"
    keep_input_resolution: bool = True
    num_video_frames_per_chunk: int = 93
    num_conditional_frames: int = 1
    default_seed: int = 2025
    default_negative_prompt: str
    edge: EdgeControlPreset


class ModelInfo(ResponseModel):
    """Which generator this API process uses, and why."""

    generator: GeneratorKind
    generator_reason: str
    code_repo: str
    code_commit: str
    components: list[PinnedComponent]
    guardrails_enabled: bool = Field(
        default=True, description="Always true: no code path disables guardrails."
    )
    cuda_available: bool
    preset: GenerationPreset


class CaptureClip(ResponseModel):
    """A real robot capture stored under `<DATA_PREFIX>capture/`."""

    key: str
    robot: str
    session: str
    name: str
    size_bytes: int
    sha256: str | None = Field(
        default=None,
        description="SHA-256 recorded in object metadata at seed time; null when missing (staging will refuse it).",
    )
    license: str | None = None
    source: str | None = None
