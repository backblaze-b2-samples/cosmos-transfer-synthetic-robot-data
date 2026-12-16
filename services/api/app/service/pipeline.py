"""One run, end to end: stage, controls, generate, gate, label, manifest.

Every stage transition is persisted to `run.json`, so the UI and CLI can follow
progress by reading B2. Any failure marks the run `failed` with the reason; the
generation log is stored either way. Nothing is written under `clips/` or to
the manifest unless the guardrail gate passed.
"""

import logging
import shutil
from datetime import UTC, datetime
from pathlib import Path

from app.config import settings
from app.config.cosmos import GENERATION_PRESET
from app.repo import keys, run_store
from app.repo.edge_control import extract_edge_control
from app.repo.generators import GenerationOutcome, Generator, GenJob
from app.repo.mp4_labels import read_labels, write_labels
from app.repo.object_store import ObjectStore, StoreAccessDenied
from app.repo.staging import StagedClip, file_sha256, stage_clip, verify_local
from app.repo.video import probe
from app.service import guardrail
from app.service.errors import WRITE_LOCK, ServiceError
from app.service.manifest import assert_complete, label_tags
from app.service.replay import compare_with_original, original_entry
from app.types import ControlRef, ManifestEntry, RunRecord, SourceClip

logger = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[4]


def staging_root() -> Path:
    path = Path(settings.staging_dir).expanduser()
    return path if path.is_absolute() else REPO_ROOT / path


def _now() -> datetime:
    return datetime.now(UTC)


def _save(store: ObjectStore, record: RunRecord, **changes) -> RunRecord:
    if changes.get("status", record.status) != record.status:
        changes.setdefault("stage_started_at", _now())
    with WRITE_LOCK:
        updated = record.model_copy(update=changes)
        run_store.save_record(store, updated)
        return updated


def _controls(store: ObjectStore, record: RunRecord, staged: list[StagedClip],
              work: Path) -> dict[str, ControlRef]:
    """Edge control per source, stored under `controls/`, keyed by source key."""
    edge = GENERATION_PRESET.edge
    refs: dict[str, ControlRef] = {}
    replay = original_entry(store, record.replay_of) if record.replay_of else None
    for clip in staged:
        local = work / "controls" / keys.control_name(clip.key)
        key = keys.run_control_key(record.run_id, clip.key)
        if replay is not None:
            # Replay conditions on the exact control the original used.
            original = replay.controls[0]
            store.download(original.key, local)
            verify_local(local, original.sha256)
        else:
            extract_edge_control(clip.path, local, edge.t_lower, edge.t_upper)
        sha = file_sha256(local)
        store.put_file(key, local, "video/mp4", {"sha256": sha, "source_key": clip.key})
        refs[clip.key] = ControlRef(key=key, sha256=sha, control_weight=edge.control_weight,
                                    edge_threshold_preset=edge.preset_edge_threshold)
    return refs


def _jobs(record: RunRecord, staged: list[StagedClip],
          controls_dir: Path) -> list[tuple[GenJob, StagedClip]]:
    """Every source times every variation, each with a fresh clip id."""
    jobs = []
    for clip in staged:
        for variation in record.variations:
            jobs.append((GenJob(
                clip_id=keys.new_id(), source_path=clip.path,
                control_path=controls_dir / keys.control_name(clip.key),
                prompt=variation.prompt,
                negative_prompt=variation.negative_prompt or GENERATION_PRESET.default_negative_prompt,
                seed=variation.seed), clip))
    return jobs


def _label(gen: Generator, record: RunRecord, job: GenJob, clip: StagedClip,
           control: ControlRef, outcome: GenerationOutcome, guard: str,
           work: Path) -> tuple[ManifestEntry, Path]:
    """Label one clip locally and build its entry; nothing is uploaded here."""
    labeled = work / "labeled" / f"{job.clip_id}.mp4"
    wanted = label_tags(gen, seed=job.seed, run_id=record.run_id, clip_id=job.clip_id,
                        source_key=clip.key)
    write_labels(outcome.outputs[job.clip_id], labeled, wanted)
    tags = {k: v for k, v in read_labels(labeled).items() if k in wanted}
    info = probe(labeled)
    sha = file_sha256(labeled)
    key = keys.run_clip_key(record.run_id, job.clip_id)
    p = GENERATION_PRESET
    entry = ManifestEntry(
        clip_id=job.clip_id, run_id=record.run_id, source_key=clip.key,
        source_sha256=clip.sha256, source_license=clip.license, prompt=job.prompt,
        negative_prompt=job.negative_prompt, seed=job.seed, controls=[control],
        generator=gen.kind, model=gen.model, model_revision=gen.model_revision,
        code_repo=gen.code_repo, code_commit=gen.code_commit, model_license=gen.model_license,
        guidance=p.guidance, num_steps=p.num_steps, resolution=p.resolution,
        width=info.width, height=info.height, fps=info.fps, num_frames=info.num_frames,
        duration_s=info.duration_s, output_key=key, output_sha256=sha,
        size_bytes=labeled.stat().st_size, guardrail=guard,
        generation_seconds=outcome.seconds.get(job.clip_id, 0.0),
        container_tags=tags,
        replay_of=record.replay_of, created_at=_now())
    return entry, labeled


def execute(store: ObjectStore, gen: Generator, run_id: str) -> RunRecord:
    record = run_store.load_record(store, run_id)
    if record is None:
        raise ServiceError(f"run {run_id} disappeared before it started")
    work = staging_root() / run_id
    outcome: GenerationOutcome | None = None
    try:
        record = _save(store, record, status="staging", started_at=_now())
        staged = [stage_clip(store, s.key, work / "sources") for s in record.sources]
        record = _save(store, record, status="controls", sources=[
            SourceClip(key=c.key, sha256=c.sha256, license=c.license) for c in staged])
        controls = _controls(store, record, staged, work)

        jobs = _jobs(record, staged, work / "controls")
        record = _save(store, record, status="generating", clips_total=len(jobs), clips_started=0)
        problems = gen.preflight()
        if problems:
            raise ServiceError("preflight failed: " + "; ".join(problems))

        def clip_started(_clip_id: str) -> None:
            nonlocal record
            record = _save(store, record, clips_started=record.clips_started + 1)

        outcome = gen.generate([j for j, _ in jobs], work / "generated", clip_started)
        run_store.save_log(store, run_id, outcome.log_text)
        guard = guardrail.evaluate(gen.kind, outcome, [j.clip_id for j, _ in jobs],
                                   {j.clip_id: (j.seed, j.prompt) for j, _ in jobs})

        record = _save(store, record, status="labeling")
        labeled = [_label(gen, record, job, clip, controls[clip.key], outcome, guard, work)
                   for job, clip in jobs]
        entries = [entry for entry, _ in labeled]
        # Gate before upload: a run that fails it leaves nothing under clips/.
        problems = assert_complete(entries)
        if problems:
            raise ServiceError("incomplete lineage: " + "; ".join(problems))
        for entry, path in labeled:
            store.put_file(entry.output_key, path, "video/mp4",
                           {"sha256": entry.output_sha256, "synthetic": "true"})
        with WRITE_LOCK:
            run_store.save_manifest(store, run_id, entries)
        comparison = compare_with_original(store, record, entries[0], work) if record.replay_of else None
        record = _save(store, record, status="complete", entries=entries,
                       replay_comparison=comparison, finished_at=_now())
    except Exception as e:  # every failure is recorded on the run, never swallowed
        logger.warning("run %s failed: %s", run_id, e)
        if outcome is None:
            run_store.save_log(store, run_id, f"run failed before generation: {e}\n")
        if isinstance(e, ServiceError):
            detail = e.detail
        elif isinstance(e, StoreAccessDenied):
            detail = str(e)  # names the operation, prefix and docs/setup-b2.md
        else:
            detail = f"{type(e).__name__}: {e}"
        record = _save(store, record, status="failed", error=detail, finished_at=_now())
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return record
