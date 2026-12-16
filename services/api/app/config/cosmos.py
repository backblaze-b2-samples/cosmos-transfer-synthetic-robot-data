"""Pinned Cosmos-Transfer2.5 components and the fixed generation preset.

Every value here was read from the pinned upstream source,
nvidia-cosmos/cosmos-transfer2.5 at tag v1.5.4
(commit 45c6f0fb4c21d4bed8907a1e153326ad4b6686c0), and from the Hugging Face
model cards at the listed revisions. Changing any of them is a model upgrade:
new manifests then record different revisions, and replay refuses old entries.
"""

from dataclasses import dataclass

from app.types import EdgeControlPreset, GenerationPreset, PinnedComponent

COSMOS_CODE_REPO = "https://github.com/nvidia-cosmos/cosmos-transfer2.5"
COSMOS_CODE_TAG = "v1.5.4"
COSMOS_CODE_COMMIT = "45c6f0fb4c21d4bed8907a1e153326ad4b6686c0"

COSMOS_MODEL = "nvidia/Cosmos-Transfer2.5-2B"
COSMOS_MODEL_REVISION = "b67b64abda3801a9aceddbff2bdb86126c06db74"
# packages/cosmos-oss/cosmos_oss/checkpoints_transfer2.py, "general/edge".
COSMOS_EDGE_CHECKPOINT = "general/edge/61f5694b-0ad5-4ecd-8ad7-c8545627d125_ema_bf16.pt"
NVIDIA_OPEN_MODEL_LICENSE = "NVIDIA Open Model License"


@dataclass(frozen=True)
class HfPin:
    """A Hugging Face repo the generator loads, at a fixed commit.

    `pinned_upstream` is True when the pinned code itself passes this revision;
    False when upstream loads the repo with no revision, so the setup script
    must point the cache's `refs/main` at `revision` and generation runs with
    HF_HUB_OFFLINE=1 (nothing unpinned can then be fetched). `files` lists the
    only files upstream downloads from the repo; empty means the whole snapshot.
    """

    repo: str
    revision: str
    license: str
    role: str
    pinned_upstream: bool
    files: tuple[str, ...] = ()


HF_PINS: tuple[HfPin, ...] = (
    HfPin(COSMOS_MODEL, COSMOS_MODEL_REVISION, NVIDIA_OPEN_MODEL_LICENSE,
          "generator (edge checkpoint)", True, (COSMOS_EDGE_CHECKPOINT,)),
    # cosmos_oss/checkpoints.py: Wan2.1 VAE file `tokenizer.pth`.
    HfPin("nvidia/Cosmos-Predict2.5-2B", "f176dc95b4a70f53ce01c4b302851595e7322b00",
          NVIDIA_OPEN_MODEL_LICENSE, "video tokenizer (tokenizer.pth)", True, ("tokenizer.pth",)),
    HfPin("nvidia/Cosmos-Reason1-7B", "3210bec0495fdc7a8d3dbb8d58da5711eab4b423",
          NVIDIA_OPEN_MODEL_LICENSE, "text encoder", True),
    # _src/imaginaire/auxiliary/guardrail/common/core.py: GUARDRAIL1_CHECKPOINT.
    HfPin("nvidia/Cosmos-Guardrail1", "d6d4bfa899a71454a700907664f3e88f503950cf",
          NVIDIA_OPEN_MODEL_LICENSE, "blocklist, video safety filter, face blur", True),
    # guardrail/qwen3guard/qwen3guard.py: from_pretrained with no revision.
    HfPin("Qwen/Qwen3Guard-Gen-0.6B", "fada3b2f655b89601929198343c94cd2f64d93cc",
          "Apache-2.0", "prompt guardrail", False),
    # guardrail/video_content_safety_filter/vision_encoder.py: no revision.
    HfPin("google/siglip-so400m-patch14-384", "9fdffc58afc957d1a03a25b10dba0329ab15c2a3",
          "Apache-2.0", "video guardrail embeddings", False),
    # _src/transfer2/networks/siglip2_image_context.py (SigLip2EmbImgContext,
    # the image-context conditioner of the control model): no revision.
    HfPin("google/siglip2-so400m-patch16-naflex", "cc24074f717b612951c2dead130904ab9b65a81e",
          "Apache-2.0", "image-context conditioner embeddings", False),
)

PINNED_COMPONENTS: tuple[PinnedComponent, ...] = (
    PinnedComponent(name="Cosmos-Transfer2.5 code", repo=COSMOS_CODE_REPO,
                    revision=COSMOS_CODE_COMMIT, license="Apache-2.0",
                    role=f"inference CLI examples/inference.py ({COSMOS_CODE_TAG})"),
    *(PinnedComponent(name=p.repo.split("/", 1)[1], repo=p.repo, revision=p.revision,
                      license=p.license, role=p.role) for p in HF_PINS),
)

# Canny thresholds of each upstream preset, copied from
# cosmos_transfer2/_src/transfer2/datasets/augmentors/control_input.py
# (AddControlInputEdge.__call__, inference branch) at the pinned commit.
CANNY_THRESHOLDS: dict[str, tuple[int, int]] = {
    "very_low": (20, 50),
    "low": (50, 100),
    "medium": (100, 200),
    "high": (200, 300),
    "very_high": (300, 400),
}
EDGE_PRESET = "medium"

# cosmos_transfer2/config.py: DEFAULT_NEGATIVE_PROMPT.
DEFAULT_NEGATIVE_PROMPT = (
    "The video captures a game playing, with bad crappy graphics and cartoonish frames. "
    "It represents a recording of old outdated games. The lighting looks very fake. "
    "The textures are very raw and basic. The geometries are very primitive. "
    "The images are very pixelated and of poor CG quality. There are many subtitles in "
    "the footage. Overall, the video is unrealistic at all."
)

GENERATION_PRESET = GenerationPreset(
    guidance=3,
    num_steps=35,
    resolution="720",
    keep_input_resolution=True,
    num_video_frames_per_chunk=93,
    num_conditional_frames=1,
    default_seed=2025,
    default_negative_prompt=DEFAULT_NEGATIVE_PROMPT,
    edge=EdgeControlPreset(
        control_weight=1.0,
        preset_edge_threshold=EDGE_PRESET,
        t_lower=CANNY_THRESHOLDS[EDGE_PRESET][0],
        t_upper=CANNY_THRESHOLDS[EDGE_PRESET][1],
    ),
)

# Log lines the pinned cosmos_transfer2/inference.py writes. The guardrail gate
# keys on them, so a version bump must re-read that file.
LOG_SAMPLE_START = "Processing sample "
LOG_PASS_PROMPT = "Passed guardrail on prompt"
LOG_PASS_VIDEO = "Passed guardrail on generated video"
LOG_BLOCKED = "Guardrail blocked"
# Which stage blocked. Prompt and negative prompt: inference.py lines 216 and 230,
# logged at critical level and raised. Video: line 327, raised after generation
# with no log line of its own, so it shows in the traceback.
LOG_BLOCKED_PROMPT = "Guardrail blocked generation. Prompt:"
LOG_BLOCKED_NEGATIVE = "Guardrail blocked generation. Negative prompt:"
LOG_BLOCKED_VIDEO = "Guardrail blocked video2world generation."
LOG_DISABLED_RE = r"Guardrail checks on \w+ are disabled"

# Upstream env flag that turns guardrails off (cosmos_transfer2/_src/imaginaire/flags.py).
SMOKE_ENV = "COSMOS_SMOKE"

# The stub generator records its own identity so replay and releases can tell
# placeholder clips from model output.
STUB_MODEL = "stub/seeded-color-transform"
STUB_REVISION = "stub-v1"
STUB_CODE_REPO = "https://github.com/backblaze-b2-samples/cosmos-transfer-synthetic-robot-data"
STUB_LICENSE = "not applicable (no model)"

# The NVIDIA Open Model License asks for this notice on anything built on Cosmos
# models; Cosmos-generated releases carry it in `_SUCCESS.json`.
COSMOS_ATTRIBUTION = "Built on NVIDIA Cosmos"


@dataclass(frozen=True)
class FixtureFile:
    path: str
    sha256: str


# Fixture source clips, from the pinned code repository's assets/ (Apache-2.0).
FIXTURE_LICENSE = "Apache-2.0"
FIXTURE_MEDIA_BASE = (
    "https://media.githubusercontent.com/media/nvidia-cosmos/cosmos-transfer2.5/"
    f"{COSMOS_CODE_COMMIT}/"
)
FIXTURE_CLIP = FixtureFile(
    "assets/robot_example/robot_input.mp4",
    "a086d31adfaf96569a793f2a911ddb7bec56c992610eaf8b37519acadfd16608",
)
FIXTURE_PROMPT = FixtureFile(
    "assets/robot_example/robot_prompt.txt",
    "036b84716f86341721c82459fd6bdca6c00c94eded60459ec11d606091fb79b2",
)
