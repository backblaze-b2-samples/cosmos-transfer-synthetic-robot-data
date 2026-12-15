"""Generation runs: create, list, read, delete, replay.

A run is edit-free by design: its sources, prompts, seeds and preset are its
lineage. Creating a run persists a `queued` record and hands the pipeline to
the single-worker job queue.
"""

from datetime import UTC, datetime

from app.config.cosmos import GENERATION_PRESET
from app.repo import keys, run_store
from app.repo.generators import Generator, select_generator
from app.repo.object_store import ObjectStore, get_object_store
from app.service import jobs, pipeline
from app.service.errors import WRITE_LOCK, ConflictError, InvalidInputError, NotFoundError
from app.service.fanout import parallel_map
from app.service.replay import check_replayable, original_entry, replay_ref
from app.types import (
    CreateRunRequest,
    DeleteRunResponse,
    RunRecord,
    RunSummary,
    SourceClip,
    Variation,
)
from app.types.runs import ACTIVE_STATUSES

INTERRUPTED = "interrupted: the API process stopped before this run finished"


def _store(store: ObjectStore | None) -> ObjectStore:
    return store or get_object_store()


def _validate_sources(req: CreateRunRequest) -> None:
    if len(set(req.source_keys)) != len(req.source_keys):
        raise InvalidInputError("source_keys contains duplicates")
    for key in req.source_keys:
        parsed = keys.parse_capture_key(key)
        if parsed is None or parsed[:2] != (req.robot, req.session) or not key.endswith(".mp4"):
            raise InvalidInputError(
                f"{key} is not an .mp4 capture of robot '{req.robot}', session '{req.session}'")


def create_run(req: CreateRunRequest, *, store: ObjectStore | None = None,
               generator: Generator | None = None, replay_of: str | None = None) -> RunRecord:
    s = _store(store)
    _validate_sources(req)
    gen = generator or select_generator()[0]
    run_id = keys.new_id()
    record = RunRecord(
        run_id=run_id, name=req.name or run_id, status="queued", generator=gen.kind,
        robot=req.robot, session=req.session,
        sources=[SourceClip(key=k) for k in req.source_keys], variations=req.variations,
        preset=GENERATION_PRESET, log_key=keys.run_log_key(run_id), replay_of=replay_of,
        created_at=datetime.now(UTC),
    )
    with WRITE_LOCK:
        run_store.save_record(s, record)
    jobs.submit(run_id, lambda: pipeline.execute(s, gen, run_id))
    return run_store.load_record(s, run_id) or record


def _settle(store: ObjectStore, record: RunRecord) -> RunRecord:
    """A run still marked active that no worker owns was interrupted."""
    if record.status in ACTIVE_STATUSES and not jobs.is_active(record.run_id):
        with WRITE_LOCK:
            record = record.model_copy(update={
                "status": "failed", "error": INTERRUPTED, "finished_at": datetime.now(UTC)})
            run_store.save_record(store, record)
    return record


def get_run(run_id: str, *, store: ObjectStore | None = None) -> RunRecord:
    s = _store(store)
    if not keys.is_run_id(run_id):
        raise NotFoundError(f"run {run_id} not found")
    record = run_store.load_record(s, run_id)
    if record is None:
        raise NotFoundError(f"run {run_id} not found")
    return _settle(s, record)


def list_runs(*, store: ObjectStore | None = None) -> list[RunSummary]:
    s = _store(store)

    def summary(run_id: str) -> RunSummary | None:
        record = run_store.load_record(s, run_id)
        if record is None:
            return None
        record = _settle(s, record)
        return RunSummary(
            run_id=record.run_id, name=record.name, status=record.status,
            generator=record.generator, clip_count=len(record.entries),
            created_at=record.created_at, finished_at=record.finished_at,
            released_as=record.released_as)

    # One run.json read per run: concurrent, still newest first.
    return [r for r in parallel_map(summary, run_store.list_run_ids(s)) if r is not None]


def delete_run(run_id: str, *, store: ObjectStore | None = None) -> DeleteRunResponse:
    s = _store(store)
    with WRITE_LOCK:
        record = get_run(run_id, store=s)
        if record.status in ACTIVE_STATUSES:
            raise ConflictError(f"run {run_id} is {record.status}; wait for it to finish")
        if record.released_as:
            raise ConflictError(
                f"run {run_id} is published as {record.released_as}; releases are immutable")
        deleted = run_store.delete_run_objects(s, run_id)
    return DeleteRunResponse(run_id=run_id, deleted_keys=deleted)


def replay_entry(run_id: str, clip_id: str, *, store: ObjectStore | None = None,
                 generator: Generator | None = None) -> RunRecord:
    """A new one-clip run with the entry's source, control, prompts, seed and preset."""
    s = _store(store)
    gen = generator or select_generator()[0]
    record = get_run(run_id, store=s)
    entry = original_entry(s, replay_ref(run_id, clip_id))
    check_replayable(entry, gen)
    req = CreateRunRequest(
        name=f"replay of {clip_id}", robot=record.robot, session=record.session,
        source_keys=[entry.source_key],
        variations=[Variation(prompt=entry.prompt, negative_prompt=entry.negative_prompt,
                              seed=entry.seed)],
    )
    return create_run(req, store=s, generator=gen, replay_of=replay_ref(run_id, clip_id))
