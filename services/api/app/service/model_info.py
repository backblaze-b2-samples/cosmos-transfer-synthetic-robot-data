"""Which generator this process uses, and the pins behind it."""

from app.config.cosmos import GENERATION_PRESET, PINNED_COMPONENTS
from app.repo.cosmos_preflight import detect_cuda
from app.repo.generators import select_generator
from app.types import ModelInfo


def model_info() -> ModelInfo:
    gen, reason = select_generator()
    cuda, _ = detect_cuda()
    # Code pins come from the active generator, so a stub process reports
    # stub-v1 (what its runs record), never the Cosmos commit it does not run.
    return ModelInfo(
        generator=gen.kind, generator_reason=reason, code_repo=gen.code_repo,
        code_commit=gen.code_commit, components=list(PINNED_COMPONENTS),
        guardrails_enabled=True, cuda_available=cuda, preset=GENERATION_PRESET,
    )
