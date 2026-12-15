"""One real Cosmos-Transfer2.5 generation on a CUDA host.

Skipped unless a CUDA GPU is visible and COSMOS_TRANSFER_DIR is set (run
`infra/gpu-vm/setup_cosmos.sh` first). Seeds the pinned fixture clip, runs it
at the trial preset with every guardrail on, checks the lineage, and writes the
measurements to `.local/gpu-validation.json` for the README's reference table.
The run stays in B2 as evidence.
"""

import json
import os
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.config import settings
from app.config.cosmos import COSMOS_CODE_COMMIT, COSMOS_MODEL_REVISION
from app.repo.cosmos_preflight import detect_cuda
from app.repo.mp4_labels import has_required_labels
from app.service import captures, jobs, releases, runs
from app.service.manifest import missing_lineage
from app.types import CreateRunRequest, Variation

pytestmark = [pytest.mark.live, pytest.mark.gpu]
REPO_ROOT = Path(__file__).resolve().parents[3]


class GpuMemorySampler(threading.Thread):
    """Peak `nvidia-smi` memory.used (MiB) sampled every 500 ms."""

    def __init__(self):
        super().__init__(daemon=True)
        self.peak, self.total, self.name = 0, 0, ""
        self._stop_event = threading.Event()

    def run(self):
        while not self._stop_event.is_set():
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total,name",
                 "--format=csv,noheader,nounits"], capture_output=True, text=True, check=False)
            if out.returncode == 0 and out.stdout.strip():
                used, total, name = [p.strip() for p in out.stdout.splitlines()[0].split(",", 2)]
                self.peak, self.total, self.name = max(self.peak, int(used)), int(total), name
            self._stop_event.wait(0.5)

    def stop(self):
        self._stop_event.set()
        self.join(timeout=5)


def test_cosmos_generation_on_gpu(monkeypatch):
    cuda, detail = detect_cuda()
    if not cuda or not (settings.cosmos_transfer_dir or os.environ.get("COSMOS_TRANSFER_DIR")):
        pytest.skip(f"needs a CUDA GPU and COSMOS_TRANSFER_DIR ({detail})")
    if not shutil.which("nvidia-smi"):
        pytest.skip("nvidia-smi not found")
    monkeypatch.setattr(settings, "generator", "cosmos")
    jobs.set_inline(True)
    robot = f"gpu-check-{secrets.token_hex(3)}"
    with tempfile.TemporaryDirectory() as tmp:
        clip, _prompt_obj = captures.fetch_fixtures(robot, "fabric-01", Path(tmp))
        prompt = captures.fixture_prompt(Path(tmp))
    sampler = GpuMemorySampler()
    sampler.start()
    started = time.monotonic()
    try:
        run = runs.create_run(CreateRunRequest(
            name="gpu-validation", robot=robot, session="fabric-01", source_keys=[clip.key],
            variations=[Variation(prompt=prompt, seed=2025)]))
    finally:
        wall = time.monotonic() - started
        sampler.stop()
        jobs.set_inline(False)

    assert run.status == "complete", run.error
    (entry,) = run.entries
    assert entry.guardrail == "passed"
    assert missing_lineage(entry) == []
    assert has_required_labels(entry.container_tags)
    assert (entry.model_revision, entry.code_commit) == (COSMOS_MODEL_REVISION, COSMOS_CODE_COMMIT)
    releases._check_publishable(run)

    out = REPO_ROOT / ".local" / "gpu-validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "measured_at": datetime.now(UTC).isoformat(), "gpu": sampler.name,
        "gpu_memory_total_mib": sampler.total, "peak_gpu_memory_mib": sampler.peak,
        "run_id": run.run_id, "clip_id": entry.clip_id, "input": clip.key,
        "width": entry.width, "height": entry.height, "fps": entry.fps,
        "num_frames": entry.num_frames, "duration_s": entry.duration_s,
        "generation_seconds": entry.generation_seconds, "run_wall_seconds": round(wall, 1),
        "model_revision": entry.model_revision, "code_commit": entry.code_commit,
    }, indent=2))
