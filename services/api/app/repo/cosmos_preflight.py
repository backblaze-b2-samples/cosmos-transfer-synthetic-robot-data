"""Checks that must hold before any Cosmos generation starts.

Each check returns a list of problems (empty = pass) so the run can fail with
every reason at once. None of them ever repairs the environment silently: a set
COSMOS_SMOKE is refused, not unset, because it means someone tried to run with
guardrails off.
"""

import os
import shutil
import subprocess
from pathlib import Path

from app.config import settings
from app.config.cosmos import COSMOS_CODE_COMMIT, HF_PINS, SMOKE_ENV


def detect_cuda() -> tuple[bool, str]:
    """(available, description) from `nvidia-smi`; never raises."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return False, "nvidia-smi not found"
    try:
        proc = subprocess.run(
            [exe, "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=15, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, f"nvidia-smi failed: {e}"
    gpus = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    if proc.returncode != 0 or not gpus:
        return False, "nvidia-smi reports no CUDA GPU"
    return True, "; ".join(gpus)


def cosmos_dir() -> Path | None:
    return Path(settings.cosmos_transfer_dir).expanduser() if settings.cosmos_transfer_dir else None


def cosmos_python() -> Path | None:
    if settings.cosmos_python:
        return Path(settings.cosmos_python).expanduser()
    base = cosmos_dir()
    return base / ".venv" / "bin" / "python" if base else None


def hf_hub_dir() -> Path:
    home = settings.hf_home or os.environ.get("HF_HOME", "")
    base = Path(home).expanduser() if home else Path.home() / ".cache" / "huggingface"
    return base / "hub"


# Next steps named in the messages below, so every refusal says what to do.
GPU_SETUP = "rerun `pnpm gpu:setup` (infra/gpu-vm/README.md)"
NO_CUDA_HINT = "on a machine without a CUDA GPU, set GENERATOR=stub in .env instead"


def check_smoke_unset(env: dict[str, str]) -> list[str]:
    # Shared by the API lifespan and the CLI, so the wording fits both.
    if env.get(SMOKE_ENV, "") != "":
        return [f"{SMOKE_ENV} is set: it disables the guardrails upstream. Unset it in "
                "the shell and in .env, then start the command again; this sample never "
                "runs with guardrails off."]
    return []


def check_code_commit(directory: Path | None) -> list[str]:
    if directory is None:
        return [f"COSMOS_TRANSFER_DIR is not set: {GPU_SETUP} on the GPU host, which "
                f"clones the pinned code and sets it; {NO_CUDA_HINT}"]
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=directory, capture_output=True,
                              text=True, timeout=15, check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"cannot read the commit of {directory}: {e}; {GPU_SETUP}"]
    if head != COSMOS_CODE_COMMIT:
        return [f"{directory} is at commit {head or 'unknown'}, expected {COSMOS_CODE_COMMIT}: "
                f"run `git -C {directory} checkout {COSMOS_CODE_COMMIT}` or {GPU_SETUP}"]
    return []


def check_hf_snapshots(hub: Path) -> list[str]:
    problems: list[str] = []
    for pin in HF_PINS:
        repo_dir = hub / ("models--" + pin.repo.replace("/", "--"))
        if not (repo_dir / "snapshots" / pin.revision).is_dir():
            problems.append(f"{pin.repo}@{pin.revision} is not in {hub}: {GPU_SETUP} "
                            "with HF_TOKEN set")
            continue
        if not pin.pinned_upstream:
            ref = repo_dir / "refs" / "main"
            current = ref.read_text().strip() if ref.is_file() else ""
            if current != pin.revision:
                problems.append(f"{pin.repo} refs/main is {current or 'missing'}, expected "
                                f"{pin.revision}: {GPU_SETUP}")
    return problems


def check_python(python: Path | None) -> list[str]:
    if python is None or not python.is_file():
        return [f"Cosmos Python interpreter not found at {python}: {GPU_SETUP}, or set "
                "COSMOS_PYTHON to the interpreter of the Cosmos venv"]
    return []


def run_preflight(env: dict[str, str]) -> list[str]:
    problems = check_smoke_unset(env)
    problems += check_code_commit(cosmos_dir())
    problems += check_python(cosmos_python())
    problems += check_hf_snapshots(hf_hub_dir())
    cuda, detail = detect_cuda()
    if not cuda:
        problems.append(f"no CUDA GPU ({detail}): Cosmos-Transfer2.5 is CUDA-only; run it on a "
                        f"GPU host prepared with `pnpm gpu:setup` (infra/gpu-vm/README.md), or "
                        f"{NO_CUDA_HINT}")
    return problems


def child_env(env: dict[str, str]) -> dict[str, str]:
    """Environment for the Cosmos subprocess: guardrail flag removed, offline caches.

    The pinned code loads each checkpoint with `uvx 'hf>=1.3.5' download ...`
    (checkpoint_db.py `_hf_download`). HF_HUB_OFFLINE keeps `hf` on the cached
    snapshots and UV_OFFLINE keeps `uvx` on its cached tool environment, so a
    run never reaches Hugging Face or PyPI; setup_cosmos.sh warms both caches
    and checks this exact call offline before it finishes."""
    out = {k: v for k, v in env.items() if k != SMOKE_ENV}
    out["HF_HUB_OFFLINE"] = "1"
    out["UV_OFFLINE"] = "1"
    if settings.hf_home:
        out["HF_HOME"] = str(Path(settings.hf_home).expanduser())
    return out
