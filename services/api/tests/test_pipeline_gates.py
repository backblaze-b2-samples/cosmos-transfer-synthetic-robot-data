"""Where the pipeline enforces its gates: preflight, lineage completeness,
publish refusals (status, guardrail, labels, synthetic label), replay
refusals (model revision, code commit) and deleting an active run.

Each test drives the service (or HTTP) entry point, so removing the gate at
its enforcement point, not just in a helper, makes the test fail.
"""

import subprocess

import pytest

from app.config import settings
from app.config.cosmos import COSMOS_CODE_COMMIT
from app.repo import cosmos_preflight as pf
from app.repo import keys, run_store
from app.repo.generators import CosmosGenerator, StubGenerator
from app.service import jobs, pipeline, releases, runs
from app.service.errors import ConflictError
from app.types import PublishReleaseRequest
from tests.test_pipeline_releases import PassingCosmos
from tests.test_pipeline_releases import request as make_request

# The real checks, kept before any test stubs them out.
REAL_CHECK_CODE_COMMIT = pf.check_code_commit
REAL_CHECK_HF_SNAPSHOTS = pf.check_hf_snapshots


class PreflightCosmos(PassingCosmos):
    """Cosmos-like generator that runs the real Cosmos preflight and records
    whether generation was ever attempted."""

    def __init__(self):
        self.generated = False

    preflight = CosmosGenerator.preflight

    def generate(self, jobs, work_dir, on_clip_start=None):
        self.generated = True
        return super().generate(jobs, work_dir, on_clip_start)


def _all_checks_pass(monkeypatch):
    monkeypatch.delenv("COSMOS_SMOKE", raising=False)
    monkeypatch.setattr(pf, "check_code_commit", lambda directory: [])
    monkeypatch.setattr(pf, "check_python", lambda python: [])
    monkeypatch.setattr(pf, "check_hf_snapshots", lambda hub: [])
    monkeypatch.setattr(pf, "detect_cuda", lambda: (True, "fake GPU"))


def _smoke_set(monkeypatch, tmp_path):
    monkeypatch.setenv("COSMOS_SMOKE", "1")
    return "COSMOS_SMOKE is set"


def _commit_mismatch(monkeypatch, tmp_path):
    repo = tmp_path / "ct25"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@example.invalid",
                    "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    monkeypatch.setattr(settings, "cosmos_transfer_dir", str(repo))
    monkeypatch.setattr(pf, "check_code_commit", REAL_CHECK_CODE_COMMIT)
    return f"expected {COSMOS_CODE_COMMIT}"


def _snapshot_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "hf_home", str(tmp_path / "empty-hf"))
    monkeypatch.setattr(pf, "check_hf_snapshots", REAL_CHECK_HF_SNAPSHOTS)
    return "is not in"


@pytest.mark.parametrize("break_one", [_smoke_set, _commit_mismatch, _snapshot_missing],
                         ids=["cosmos-smoke-set", "commit-mismatch", "snapshot-missing"])
def test_failed_preflight_stops_the_run_before_generation(
        seeded, memstore, monkeypatch, tmp_path, break_one):
    _all_checks_pass(monkeypatch)
    reason = break_one(monkeypatch, tmp_path)
    gen = PreflightCosmos()

    record = runs.create_run(make_request(seeded), generator=gen)

    assert record.status == "failed"
    assert record.error.startswith("preflight failed") and reason in record.error
    assert gen.generated is False
    prefix = keys.run_prefix(record.run_id)
    assert not [k for k in memstore.objects if k.startswith(prefix + "clips/")]
    assert keys.run_manifest_key(record.run_id) not in memstore.objects


def test_incomplete_entry_uploads_no_clip(seeded, memstore, monkeypatch):
    # The completeness gate runs before any labeled clip reaches B2, so a run
    # that fails it leaves nothing under its clips/ prefix.
    monkeypatch.setattr(pipeline, "read_labels", lambda path: {})
    record = runs.create_run(make_request(seeded))
    assert record.status == "failed"
    assert memstore.list_objects(keys.run_prefix(record.run_id) + "clips/") == []


def test_passing_preflight_lets_the_run_complete(seeded, memstore, monkeypatch):
    """Control for the test above: the same generator completes when every check passes."""
    _all_checks_pass(monkeypatch)
    gen = PreflightCosmos()
    record = runs.create_run(make_request(seeded), generator=gen)
    assert record.status == "complete", record.error
    assert gen.generated is True


def test_incomplete_entry_fails_the_run_and_writes_no_manifest(seeded, memstore, monkeypatch):
    # The clip loses its container tags, so its entry misses the synthetic labels.
    monkeypatch.setattr(pipeline, "read_labels", lambda path: {})
    record = runs.create_run(make_request(seeded))
    assert record.status == "failed"
    assert record.error.startswith("incomplete lineage") and "container_tags" in record.error
    assert record.entries == []
    assert keys.run_manifest_key(record.run_id) not in memstore.objects


def _tamper(memstore, run_id: str, **entry_changes):
    record = run_store.load_record(memstore, run_id)
    entries = [e.model_copy(update=entry_changes) for e in record.entries]
    run_store.save_record(memstore, record.model_copy(update={"entries": entries}))


def test_publish_refuses_cosmos_run_whose_entries_did_not_pass_guardrails(seeded, memstore):
    run = runs.create_run(make_request(seeded), generator=PassingCosmos())
    assert run.status == "complete", run.error
    _tamper(memstore, run.run_id, guardrail="not-applicable-stub")
    with pytest.raises(ConflictError, match="guardrail gate"):
        releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))
    assert not memstore.list_objects(keys.release_prefix("ds", 1))


def test_publish_refuses_complete_run_with_entry_missing_labels(seeded, memstore):
    run = runs.create_run(make_request(seeded))
    _tamper(memstore, run.run_id, container_tags={})
    with pytest.raises(ConflictError, match="missing lineage or labels"):
        releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))
    assert not memstore.list_objects(keys.release_prefix("ds", 1))


@pytest.mark.asyncio
async def test_publish_route_returns_409_for_unpassed_guardrail(client, seeded, memstore):
    run = runs.create_run(make_request(seeded), generator=PassingCosmos())
    _tamper(memstore, run.run_id, guardrail="not-applicable-stub")
    resp = await client.post("/releases", json={"dataset": "ds", "run_id": run.run_id})
    assert resp.status_code == 409 and "guardrail" in resp.json()["detail"]


def _run_with_status(memstore, seeded, status: str) -> str:
    """A run that completed with lineage-complete entries, then recorded as `status`."""
    run = runs.create_run(make_request(seeded))
    assert run.status == "complete" and run.entries, run.error
    run_store.save_record(memstore, run.model_copy(update={"status": status}))
    return run.run_id


@pytest.mark.parametrize("status", ["failed", "generating"])
def test_publish_refuses_run_that_is_not_complete(seeded, memstore, status):
    run_id = _run_with_status(memstore, seeded, status)
    with pytest.raises(ConflictError, match="only complete runs publish"):
        releases.publish(PublishReleaseRequest(dataset="ds", run_id=run_id))
    assert not memstore.list_objects(keys.release_prefix("ds", 1))


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["failed", "generating"])
async def test_publish_route_returns_409_for_run_that_is_not_complete(
        client, seeded, memstore, status):
    run_id = _run_with_status(memstore, seeded, status)
    resp = await client.post("/releases", json={"dataset": "ds", "run_id": run_id})
    assert resp.status_code == 409 and "only complete runs publish" in resp.json()["detail"]
    assert not memstore.list_objects(keys.release_prefix("ds", 1))


@pytest.fixture
def active_run(seeded, memstore, request):
    """A run whose record says queued or running and that the worker owns."""
    run = runs.create_run(make_request(seeded))
    run_store.save_record(memstore, run.model_copy(update={"status": request.param}))
    with jobs._lock:
        jobs._active.add(run.run_id)
    yield run.run_id
    with jobs._lock:
        jobs._active.discard(run.run_id)


@pytest.mark.parametrize("active_run", ["queued", "generating"], indirect=True)
def test_delete_refuses_queued_or_running_run(active_run, memstore):
    with pytest.raises(ConflictError, match="wait for it to finish"):
        runs.delete_run(active_run)
    assert memstore.list_objects(keys.run_prefix(active_run))


@pytest.mark.asyncio
@pytest.mark.parametrize("active_run", ["queued", "generating"], indirect=True)
async def test_delete_route_returns_409_for_active_run(client, active_run):
    assert (await client.delete(f"/runs/{active_run}")).status_code == 409


# The synthetic label is a Literal on ManifestEntry, but `model_copy(update=...)`
# (used by the pipeline and by publish) skips validation, so `missing_lineage`
# is the guard that actually runs. Each case below builds the entry that way.
NOT_SYNTHETIC = [{"synthetic": False}, {"synthetic_label": "real"}]
NOT_SYNTHETIC_IDS = ["synthetic-false", "wrong-synthetic-label"]


def _serve_with_entries_changed(monkeypatch, run, change: dict):
    """Make publish read `run` with every entry changed via model_copy."""
    entries = [e.model_copy(update=change) for e in run.entries]
    record = run.model_copy(update={"entries": entries})
    monkeypatch.setattr(releases, "get_run", lambda run_id, store=None: record)


@pytest.mark.parametrize("change", NOT_SYNTHETIC, ids=NOT_SYNTHETIC_IDS)
def test_publish_refuses_entry_not_labeled_synthetic(seeded, memstore, monkeypatch, change):
    run = runs.create_run(make_request(seeded))
    assert run.status == "complete", run.error
    _serve_with_entries_changed(monkeypatch, run, change)
    with pytest.raises(ConflictError, match="synthetic label"):
        releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))
    assert not memstore.list_objects(keys.release_prefix("ds", 1))


@pytest.mark.asyncio
@pytest.mark.parametrize("change", NOT_SYNTHETIC, ids=NOT_SYNTHETIC_IDS)
async def test_publish_route_returns_409_for_entry_not_labeled_synthetic(
        client, seeded, memstore, monkeypatch, change):
    run = runs.create_run(make_request(seeded))
    _serve_with_entries_changed(monkeypatch, run, change)
    resp = await client.post("/releases", json={"dataset": "ds", "run_id": run.run_id})
    assert resp.status_code == 409 and "synthetic label" in resp.json()["detail"]
    assert not memstore.list_objects(keys.release_prefix("ds", 1))


@pytest.mark.parametrize("change", NOT_SYNTHETIC, ids=NOT_SYNTHETIC_IDS)
def test_run_with_entry_not_labeled_synthetic_fails_and_uploads_no_clip(
        seeded, memstore, monkeypatch, change):
    real_label = pipeline._label

    def label_then_change(*args):
        entry, path = real_label(*args)
        return entry.model_copy(update=change), path

    monkeypatch.setattr(pipeline, "_label", label_then_change)
    record = runs.create_run(make_request(seeded))
    assert record.status == "failed"
    assert record.error.startswith("incomplete lineage") and "synthetic label" in record.error
    assert memstore.list_objects(keys.run_prefix(record.run_id) + "clips/") == []
    assert keys.run_manifest_key(record.run_id) not in memstore.objects


class OtherRevisionStub(StubGenerator):
    model_revision = "0" * 40


class OtherCommitStub(StubGenerator):
    code_commit = "0" * 40


@pytest.mark.parametrize("gen_cls", [OtherRevisionStub, OtherCommitStub],
                         ids=["model-revision", "code-commit"])
def test_replay_refuses_entry_from_other_revision_or_commit(seeded, memstore, gen_cls):
    run = runs.create_run(make_request(seeded))
    with pytest.raises(ConflictError, match="the pinned ones are"):
        runs.replay_entry(run.run_id, run.entries[0].clip_id, generator=gen_cls())
    assert run_store.list_run_ids(memstore) == [run.run_id]


@pytest.mark.asyncio
@pytest.mark.parametrize("gen_cls", [OtherRevisionStub, OtherCommitStub],
                         ids=["model-revision", "code-commit"])
async def test_replay_route_returns_409_for_other_revision_or_commit(
        client, seeded, memstore, monkeypatch, gen_cls):
    run = runs.create_run(make_request(seeded))
    monkeypatch.setattr(runs, "select_generator", lambda: (gen_cls(), "test"))
    resp = await client.post(f"/runs/{run.run_id}/entries/{run.entries[0].clip_id}/replay")
    assert resp.status_code == 409 and "the pinned ones are" in resp.json()["detail"]
    assert run_store.list_run_ids(memstore) == [run.run_id]
