"""Which generator this process uses, and the pins behind it."""

from app.config.cosmos import (
    COSMOS_CODE_COMMIT,
    COSMOS_CODE_REPO,
    GENERATION_PRESET,
    PINNED_COMPONENTS,
)
from app.repo.cosmos_preflight import detect_cuda
from app.repo.generators import select_generator
from app.types import ModelInfo


def model_info() -> ModelInfo:
    gen, reason = select_generator()
    cuda, _ = detect_cuda()
    return ModelInfo(
        generator=gen.kind, generator_reason=reason, code_repo=COSMOS_CODE_REPO,
        code_commit=COSMOS_CODE_COMMIT, components=list(PINNED_COMPONENTS),
        guardrails_enabled=True, cuda_available=cuda, preset=GENERATION_PRESET,
    )
