"""Cosmos subprocess contract and preflight, with a fake upstream CLI."""

import json
import subprocess
import sys
import textwrap
from pathlib import Path

from app.config import settings
from app.config.cosmos import COSMOS_CODE_COMMIT, HF_PINS
from app.repo import cosmos_preflight as pf
from app.repo.generators import CosmosGenerator, GenJob, build_command, build_spec


def job(tmp_path, cid="c1") -> GenJob:
    return GenJob(clip_id=cid, source_path=tmp_path / "s.mp4", control_path=tmp_path / "e.mp4",
                  prompt="p", negative_prompt="n", seed=7)


def test_command_passes_all_specs_once_with_no_keep_going(tmp_path):
    cmd = build_command(Path("/py"), [tmp_path / "a.json", tmp_path / "b.json"], tmp_path / "o")
    assert cmd[:2] == ["/py", "examples/inference.py"]
    assert cmd.count("-i") == 1 and cmd[-1] == "--no-keep-going"
    assert str(tmp_path / "a.json") in cmd and str(tmp_path / "b.json") in cmd
    # Upstream exposes `disable_guardrails` (cosmos_transfer2/config.py) as a CLI
    # switch; the sample must never pass it, in any spelling.
    assert "--disable-guardrails" not in cmd
    assert not [arg for arg in cmd if "disable" in arg.replace("_", "-").lower()]


def test_spec_carries_preset_and_stored_control(tmp_path):
    spec = build_spec(job(tmp_path))
    assert spec["name"] == "c1" and spec["seed"] == 7 and spec["guidance"] == 3
    assert spec["num_steps"] == 35 and spec["keep_input_resolution"] is True
    assert spec["edge"] == {"control_path": str((tmp_path / "e.mp4").resolve()),
                            "control_weight": 1.0, "preset_edge_threshold": "medium"}


def test_child_process_vars_strip_smoke_and_force_offline():
    child = pf.child_env({"COSMOS_SMOKE": "1", "PATH": "/bin"})
    assert "COSMOS_SMOKE" not in child
    assert child["HF_HUB_OFFLINE"] == "1" and child["PATH"] == "/bin"
    # The pinned code runs `uvx 'hf>=1.3.5' download` at model load: uvx must
    # resolve that tool from its cache instead of asking PyPI.
    assert child["UV_OFFLINE"] == "1"


def test_smoke_set_is_refused_with_wording_for_api_and_cli():
    (problem,) = pf.check_smoke_unset({"COSMOS_SMOKE": "1"})
    assert "Unset it" in problem and "start the command again" in problem
    assert "restart the API" not in problem  # the CLI shares this message
    assert pf.check_smoke_unset({}) == []


def test_commit_mismatch_is_refused_with_the_fix(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@example.invalid",
                    "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    (problem,) = pf.check_code_commit(tmp_path)
    assert "expected " + COSMOS_CODE_COMMIT in problem
    assert f"checkout {COSMOS_CODE_COMMIT}" in problem and "pnpm gpu:setup" in problem


def test_unset_cosmos_dir_names_gpu_setup_and_the_stub():
    (problem,) = pf.check_code_commit(None)
    assert problem.startswith("COSMOS_TRANSFER_DIR is not set")
    assert "pnpm gpu:setup" in problem and "infra/gpu-vm/README.md" in problem
    assert "GENERATOR=stub" in problem


def test_missing_cuda_names_gpu_host_and_the_stub(monkeypatch, tmp_path):
    monkeypatch.setattr(pf, "detect_cuda", lambda: (False, "nvidia-smi not found"))
    monkeypatch.setattr(settings, "hf_home", str(tmp_path))
    (problem,) = [p for p in pf.run_preflight({}) if p.startswith("no CUDA GPU")]
    assert "nvidia-smi not found" in problem
    assert "pnpm gpu:setup" in problem and "infra/gpu-vm/README.md" in problem
    assert "GENERATOR=stub" in problem


def make_cache(hub: Path, *, main_ok: bool = True) -> None:
    for pin in HF_PINS:
        d = hub / ("models--" + pin.repo.replace("/", "--"))
        (d / "snapshots" / pin.revision).mkdir(parents=True)
        (d / "refs").mkdir()
        (d / "refs" / "main").write_text(pin.revision if main_ok else "0" * 40)


def test_hf_snapshots(tmp_path):
    missing = pf.check_hf_snapshots(tmp_path / "empty")
    assert len(missing) == len(HF_PINS)
    assert all("pnpm gpu:setup" in p and "HF_TOKEN" in p for p in missing)
    make_cache(tmp_path / "ok")
    assert pf.check_hf_snapshots(tmp_path / "ok") == []
    make_cache(tmp_path / "drift", main_ok=False)
    problems = pf.check_hf_snapshots(tmp_path / "drift")
    assert problems and all("refs/main" in p and "pnpm gpu:setup" in p for p in problems)
    assert len(problems) == sum(1 for p in HF_PINS if not p.pinned_upstream)


FAKE_CLI = textwrap.dedent("""
    import json, os, sys
    from pathlib import Path
    args = sys.argv[1:]
    specs = args[args.index("-i") + 1: args.index("-o")]
    out = Path(args[args.index("-o") + 1]); out.mkdir(parents=True, exist_ok=True)
    Path(os.environ["FAKE_DUMP"]).write_text(json.dumps({
        "argv": args, "offline": os.environ.get("HF_HUB_OFFLINE"),
        "uv_offline": os.environ.get("UV_OFFLINE"),
        "smoke": os.environ.get("COSMOS_SMOKE"), "cwd": os.getcwd()}))
    for i, s in enumerate(specs, 1):
        name = json.loads(Path(s).read_text())["name"]
        print(f"[{i}/{len(specs)}] Processing sample {name}")
        print("Passed guardrail on prompt"); print("Passed guardrail on generated video")
        (out / f"{name}.mp4").write_bytes(b"video")
""")


def test_generate_runs_cli_with_guarded_child_process(tmp_path, monkeypatch):
    code_dir = tmp_path / "ct25"
    (code_dir / "examples").mkdir(parents=True)
    (code_dir / "examples" / "inference.py").write_text(FAKE_CLI)
    monkeypatch.setattr(settings, "cosmos_transfer_dir", str(code_dir))
    monkeypatch.setattr(settings, "cosmos_python", sys.executable)
    monkeypatch.setenv("COSMOS_SMOKE", "1")
    monkeypatch.setenv("FAKE_DUMP", str(tmp_path / "dump.json"))
    result = CosmosGenerator().generate([job(tmp_path, "c1"), job(tmp_path, "c2")], tmp_path / "w")
    seen = json.loads((tmp_path / "dump.json").read_text())
    assert seen["offline"] == "1" and seen["uv_offline"] == "1" and seen["smoke"] is None
    assert Path(seen["cwd"]).resolve() == code_dir.resolve()
    assert "--no-keep-going" in seen["argv"]
    assert result.exit_code == 0 and set(result.outputs) == {"c1", "c2"}
    assert set(result.seconds) == {"c1", "c2"}
    assert "Passed guardrail on generated video" in result.log_text


def test_generate_reports_each_clip_as_the_cli_starts_it(tmp_path, monkeypatch):
    """The run page shows "clip i of N" while Cosmos works, from these callbacks."""
    code_dir = tmp_path / "ct25"
    (code_dir / "examples").mkdir(parents=True)
    (code_dir / "examples" / "inference.py").write_text(FAKE_CLI)
    monkeypatch.setattr(settings, "cosmos_transfer_dir", str(code_dir))
    monkeypatch.setattr(settings, "cosmos_python", sys.executable)
    monkeypatch.setenv("FAKE_DUMP", str(tmp_path / "dump.json"))
    started: list[str] = []
    CosmosGenerator().generate([job(tmp_path, "c1"), job(tmp_path, "c2")], tmp_path / "w",
                               on_clip_start=started.append)
    assert started == ["c1", "c2"]
