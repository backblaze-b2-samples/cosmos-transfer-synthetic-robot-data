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


def check_smoke_unset(env: dict[str, str]) -> list[str]:
    if env.get(SMOKE_ENV, "") != "":
        return [f"{SMOKE_ENV} is set: it disables the guardrails upstream. Unset it "
                "and restart the API; this sample never runs with guardrails off."]
    return []


def check_code_commit(directory: Path | None) -> list[str]:
    if directory is None:
        return ["COSMOS_TRANSFER_DIR is not set"]
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=directory, capture_output=True,
                              text=True, timeout=15, check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"cannot read the commit of {directory}: {e}"]
    if head != COSMOS_CODE_COMMIT:
        return [f"{directory} is at commit {head or 'unknown'}, expected {COSMOS_CODE_COMMIT}"]
    return []


def check_hf_snapshots(hub: Path) -> list[str]:
    problems: list[str] = []
    for pin in HF_PINS:
        repo_dir = hub / ("models--" + pin.repo.replace("/", "--"))
        if not (repo_dir / "snapshots" / pin.revision).is_dir():
            problems.append(f"{pin.repo}@{pin.revision} is not in {hub}; run infra/gpu-vm/setup_cosmos.sh")
            continue
        if not pin.pinned_upstream:
            ref = repo_dir / "refs" / "main"
            current = ref.read_text().strip() if ref.is_file() else ""
            if current != pin.revision:
                problems.append(f"{pin.repo} refs/main is {current or 'missing'}, expected {pin.revision}")
    return problems


def check_python(python: Path | None) -> list[str]:
    if python is None or not python.is_file():
        return [f"Cosmos Python interpreter not found at {python}; set COSMOS_PYTHON"]
    return []


def run_preflight(env: dict[str, str]) -> list[str]:
    problems = check_smoke_unset(env)
    problems += check_code_commit(cosmos_dir())
    problems += check_python(cosmos_python())
    problems += check_hf_snapshots(hf_hub_dir())
    cuda, detail = detect_cuda()
    if not cuda:
        problems.append(f"no CUDA GPU: {detail}")
    return problems


def child_env(env: dict[str, str]) -> dict[str, str]:
    """Environment for the Cosmos subprocess: guardrail flag removed, offline hub."""
    out = {k: v for k, v in env.items() if k != SMOKE_ENV}
    out["HF_HUB_OFFLINE"] = "1"
    if settings.hf_home:
        out["HF_HOME"] = str(Path(settings.hf_home).expanduser())
    return out
