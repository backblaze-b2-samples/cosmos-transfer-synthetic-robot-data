"""Video generators: the real Cosmos-Transfer2.5 CLI and a CPU stub.

Both take a list of jobs (one per output clip) and return the raw outcome: exit
code, full log and output files. Deciding whether that outcome passed the
guardrail gate is the service layer's job (`service/guardrail.py`), so the
rule lives in one place for both generators.
"""

import json
import os
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import numpy as np

from app.config import settings
from app.config.cosmos import (
    COSMOS_CODE_COMMIT,
    COSMOS_CODE_REPO,
    COSMOS_MODEL,
    COSMOS_MODEL_REVISION,
    GENERATION_PRESET,
    LOG_SAMPLE_START,
    NVIDIA_OPEN_MODEL_LICENSE,
    STUB_CODE_REPO,
    STUB_LICENSE,
    STUB_MODEL,
    STUB_REVISION,
)
from app.repo import cosmos_preflight
from app.repo.video import iter_frames, write_video

# Called with a clip id as the generator starts that clip (progress only).
ClipStarted = Callable[[str], None] | None


@dataclass(frozen=True)
class GenJob:
    clip_id: str
    source_path: Path
    control_path: Path
    prompt: str
    negative_prompt: str
    seed: int


@dataclass
class GenerationOutcome:
    exit_code: int
    log_text: str
    outputs: dict[str, Path] = field(default_factory=dict)
    seconds: dict[str, float] = field(default_factory=dict)


class Generator(Protocol):
    kind: str
    model: str
    model_revision: str
    code_repo: str
    code_commit: str
    model_license: str

    def preflight(self) -> list[str]: ...
    def generate(self, jobs: list[GenJob], work_dir: Path,
                 on_clip_start: ClipStarted = None) -> GenerationOutcome: ...


class StubGenerator:
    """Deterministic placeholder: a seed-driven color transform of the source.

    No model, CPU only, seconds per clip. Same source and seed give the same
    video stream, which is what the replay self-test relies on.
    """

    kind = "stub"
    model = STUB_MODEL
    model_revision = STUB_REVISION
    code_repo = STUB_CODE_REPO
    code_commit = STUB_REVISION
    model_license = STUB_LICENSE

    def preflight(self) -> list[str]:
        return []

    def generate(self, jobs: list[GenJob], work_dir: Path,
                 on_clip_start: ClipStarted = None) -> GenerationOutcome:
        lines = ["[stub] no model loaded; guardrails do not apply to placeholder clips"]
        outcome = GenerationOutcome(exit_code=0, log_text="")
        for job in jobs:
            started = time.monotonic()
            if on_clip_start:
                on_clip_start(job.clip_id)
            lines.append(f"[stub] {LOG_SAMPLE_START}{job.clip_id} seed={job.seed}")
            rng = np.random.default_rng(job.seed)
            mix = np.eye(3) + rng.uniform(-0.35, 0.35, size=(3, 3))
            offset = rng.uniform(-30, 30, size=3)
            meta, frames = iter_frames(job.source_path)
            transformed = (
                np.clip(f.astype(np.float32) @ mix.T + offset, 0, 255).astype(np.uint8)
                for f in frames
            )
            out = work_dir / f"{job.clip_id}.mp4"
            write_video(out, transformed, tuple(meta["size"]), float(meta["fps"]))
            outcome.outputs[job.clip_id] = out
            outcome.seconds[job.clip_id] = round(time.monotonic() - started, 3)
            lines.append(f"[stub] wrote {out.name}")
        outcome.log_text = "\n".join(lines) + "\n"
        return outcome


def build_spec(job: GenJob) -> dict:
    """The upstream inference JSON for one clip: the trial preset plus inputs."""
    p = GENERATION_PRESET
    return {
        "name": job.clip_id,
        "video_path": str(job.source_path.resolve()),
        "prompt": job.prompt,
        "negative_prompt": job.negative_prompt,
        "seed": job.seed,
        "guidance": p.guidance,
        "num_steps": p.num_steps,
        "resolution": p.resolution,
        "keep_input_resolution": p.keep_input_resolution,
        "num_video_frames_per_chunk": p.num_video_frames_per_chunk,
        "num_conditional_frames": p.num_conditional_frames,
        "edge": {
            "control_path": str(job.control_path.resolve()),
            "control_weight": p.edge.control_weight,
            "preset_edge_threshold": p.edge.preset_edge_threshold,
        },
    }


def build_command(python: Path, specs: list[Path], out_dir: Path) -> list[str]:
    """One call for the whole run: the pinned CLI accepts several `-i` files
    and loads the model once for all of them."""
    return [str(python), "examples/inference.py", "-i", *[str(s) for s in specs],
            "-o", str(out_dir), "--no-keep-going"]


class CosmosGenerator:
    """Runs the pinned upstream CLI in its own Python 3.10 venv.

    The API process never imports torch. Guardrails stay on: the child env has
    COSMOS_SMOKE removed, `--no-keep-going` makes a block fail the process, and
    HF_HUB_OFFLINE=1 with UV_OFFLINE=1 keeps every weight at its pinned snapshot
    and the `uvx hf` loader off the network.
    """

    kind = "cosmos"
    model = COSMOS_MODEL
    model_revision = COSMOS_MODEL_REVISION
    code_repo = COSMOS_CODE_REPO
    code_commit = COSMOS_CODE_COMMIT
    model_license = NVIDIA_OPEN_MODEL_LICENSE

    def preflight(self) -> list[str]:
        return cosmos_preflight.run_preflight(dict(os.environ))

    def generate(self, jobs: list[GenJob], work_dir: Path,
                 on_clip_start: ClipStarted = None) -> GenerationOutcome:
        spec_dir, out_dir = work_dir / "specs", work_dir / "outputs"
        spec_dir.mkdir(parents=True, exist_ok=True)
        specs = []
        for job in jobs:
            path = spec_dir / f"{job.clip_id}.json"
            path.write_text(json.dumps(build_spec(job), indent=2))
            specs.append(path)
        cmd = build_command(cosmos_preflight.cosmos_python(), specs, out_dir)
        return _stream(cmd, cosmos_preflight.cosmos_dir(),
                       cosmos_preflight.child_env(dict(os.environ)), jobs, out_dir,
                       on_clip_start)


def _stream(cmd: list[str], cwd: Path | None, env: dict[str, str], jobs: list[GenJob],
            out_dir: Path, on_clip_start: ClipStarted = None) -> GenerationOutcome:
    """Run the CLI, timing each clip from its "Processing sample" line."""
    names = {j.clip_id for j in jobs}
    log: list[str] = [f"$ {' '.join(cmd)}"]
    starts: dict[str, float] = {}
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1)
    timer = threading.Timer(settings.cosmos_timeout_seconds, proc.kill)
    timer.start()
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            log.append(line.rstrip("\n"))
            if LOG_SAMPLE_START in line:
                name = line.split(LOG_SAMPLE_START, 1)[1].strip().split()[0]
                if name in names and name not in starts:
                    starts[name] = time.monotonic()
                    if on_clip_start:
                        on_clip_start(name)
        code = proc.wait()
    finally:
        timer.cancel()
    end = time.monotonic()
    ordered = sorted(starts.items(), key=lambda kv: kv[1])
    seconds = {name: round((ordered[i + 1][1] if i + 1 < len(ordered) else end) - t, 3)
               for i, (name, t) in enumerate(ordered)}
    outputs = {j.clip_id: out_dir / f"{j.clip_id}.mp4" for j in jobs
               if (out_dir / f"{j.clip_id}.mp4").is_file()}
    return GenerationOutcome(exit_code=code, log_text="\n".join(log) + "\n",
                             outputs=outputs, seconds=seconds)


def select_generator() -> tuple[Generator, str]:
    """GENERATOR=auto picks Cosmos only with a CUDA GPU and COSMOS_TRANSFER_DIR.

    Cosmos-Transfer2.5 is CUDA-only upstream (flash-attn); there is no MPS or
    CPU path, so every other machine gets the stub.
    """
    choice = settings.generator.strip().lower() or "auto"
    if choice == "stub":
        return StubGenerator(), "GENERATOR=stub"
    if choice == "cosmos":
        return CosmosGenerator(), "GENERATOR=cosmos"
    cuda, detail = cosmos_preflight.detect_cuda()
    if cuda and settings.cosmos_transfer_dir:
        return CosmosGenerator(), f"auto: CUDA GPU found ({detail}) and COSMOS_TRANSFER_DIR set"
    if cuda:
        return StubGenerator(), "auto: CUDA GPU found but COSMOS_TRANSFER_DIR is not set"
    return StubGenerator(), f"auto: {detail}; Cosmos-Transfer2.5 is CUDA-only"
