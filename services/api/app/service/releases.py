"""Immutable, versioned dataset releases.

Publish copies a complete run's clips and controls server-side into
`releases/<dataset>/v<N>/`, writes the release manifest, and writes
`_SUCCESS.json` LAST. A release without `_SUCCESS.json` is incomplete and never
listed as published. Nothing here edits or deletes a release.
"""

import hashlib
from datetime import UTC, datetime

from app.config.cosmos import COSMOS_ATTRIBUTION
from app.repo import keys, release_store, run_store
from app.repo.object_store import ObjectStore, get_object_store
from app.service.errors import WRITE_LOCK, ConflictError, NotFoundError
from app.service.fanout import parallel_map
from app.service.manifest import assert_complete
from app.service.runs import get_run
from app.types import (
    ChecksumMismatch,
    ManifestEntry,
    PublishReleaseRequest,
    ReleaseObject,
    ReleaseRecord,
    ReleaseSuccess,
    ReleaseSummary,
    ReleaseVerification,
)

PASSING_GUARDRAIL = {"cosmos": "passed", "stub": "not-applicable-stub"}
ATTRIBUTION = {"cosmos": COSMOS_ATTRIBUTION}


def _store(store: ObjectStore | None) -> ObjectStore:
    return store or get_object_store()


def _check_publishable(record) -> None:
    if record.status != "complete":
        raise ConflictError(f"run {record.run_id} is {record.status}; only complete runs publish")
    if record.released_as:
        raise ConflictError(f"run {record.run_id} is already published as {record.released_as}")
    wanted = PASSING_GUARDRAIL.get(record.generator)
    if wanted is None or any(e.guardrail != wanted for e in record.entries):
        raise ConflictError(f"run {record.run_id} did not pass its guardrail gate")
    problems = assert_complete(record.entries)
    if problems:
        raise ConflictError("run has entries missing lineage or labels: " + "; ".join(problems))


def _release_entry(entry: ManifestEntry, dataset: str, version: int) -> ManifestEntry:
    def move(key: str) -> str:
        return keys.release_object_key(dataset, version, key, entry.run_id)
    return entry.model_copy(update={
        "output_key": move(entry.output_key), "run_output_key": entry.output_key,
        "controls": [c.model_copy(update={"key": move(c.key), "run_key": c.key})
                     for c in entry.controls]})


def publish(req: PublishReleaseRequest, *, store: ObjectStore | None = None) -> ReleaseRecord:
    s = _store(store)
    with WRITE_LOCK:
        record = get_run(req.run_id, store=s)
        _check_publishable(record)
        version = release_store.next_version(s, req.dataset)
        prefix = keys.release_prefix(req.dataset, version)
        if release_store.prefix_has_objects(s, prefix):
            raise ConflictError(f"{prefix} already has objects; releases are never overwritten")

        objects: dict[str, ReleaseObject] = {}
        entries = [_release_entry(e, req.dataset, version) for e in record.entries]
        for original, moved in zip(record.entries, entries, strict=True):
            s.copy(original.output_key, moved.output_key)
            objects[moved.output_key] = ReleaseObject(
                key=moved.output_key, sha256=original.output_sha256, size_bytes=original.size_bytes)
            for src, dst in zip(original.controls, moved.controls, strict=True):
                if dst.key not in objects:
                    s.copy(src.key, dst.key)
                    head = s.head(dst.key)
                    objects[dst.key] = ReleaseObject(key=dst.key, sha256=src.sha256,
                                                     size_bytes=head.size_bytes if head else 0)
        manifest = run_store.manifest_bytes(entries)
        manifest_key = keys.release_manifest_key(req.dataset, version)
        s.put_bytes(manifest_key, manifest, run_store.JSONL,
                    {"sha256": hashlib.sha256(manifest).hexdigest()})
        objects[manifest_key] = ReleaseObject(key=manifest_key, size_bytes=len(manifest),
                                              sha256=hashlib.sha256(manifest).hexdigest())
        first = record.entries[0]
        success = ReleaseSuccess(
            dataset=req.dataset, version=version, run_id=record.run_id,
            created_at=datetime.now(UTC), generator=record.generator, model=first.model,
            model_revision=first.model_revision,
            attribution=ATTRIBUTION.get(record.generator), object_count=len(objects),
            objects=sorted(objects.values(), key=lambda o: o.key))
        release_store.write_success(s, success)  # last: marks the release complete
        run_store.save_record(s, record.model_copy(
            update={"released_as": f"{req.dataset}/v{version}"}))
    return ReleaseRecord(dataset=req.dataset, version=version, prefix=prefix,
                         success=success, entries=entries)


def list_releases(dataset: str | None = None, *, store: ObjectStore | None = None) -> list[ReleaseSummary]:
    s = _store(store)
    names = [dataset] if dataset else release_store.datasets(s)

    def summary(release: tuple[str, int]) -> ReleaseSummary:
        name, version = release
        prefix = keys.release_prefix(name, version)
        success = release_store.read_success(s, name, version)
        if success is None:
            return ReleaseSummary(dataset=name, version=version, prefix=prefix,
                                  object_count=len(s.list_objects(prefix)), complete=False)
        return ReleaseSummary(dataset=name, version=version, prefix=prefix,
                              run_id=success.run_id, object_count=success.object_count,
                              created_at=success.created_at, complete=True)

    # One listing per dataset and one _SUCCESS.json read per version, concurrent,
    # in dataset then version order.
    per_dataset = parallel_map(lambda name: release_store.versions(s, name), names)
    pairs = [(name, v) for name, vs in zip(names, per_dataset, strict=True) for v in vs]
    return parallel_map(summary, pairs)


def _success_or_404(s: ObjectStore, dataset: str, version: int) -> ReleaseSuccess:
    if not keys.is_slug(dataset) or version < 1:
        raise NotFoundError(f"release {dataset}/v{version} not found")
    success = release_store.read_success(s, dataset, version)
    if success is None:
        raise NotFoundError(f"release {dataset}/v{version} not found or incomplete (no _SUCCESS.json)")
    return success


def get_release(dataset: str, version: int, *, store: ObjectStore | None = None) -> ReleaseRecord:
    s = _store(store)
    success = _success_or_404(s, dataset, version)
    entries = run_store.parse_manifest(s.get_bytes(keys.release_manifest_key(dataset, version)))
    return ReleaseRecord(dataset=dataset, version=version,
                         prefix=keys.release_prefix(dataset, version),
                         success=success, entries=entries)


def verify_release(dataset: str, version: int, *, store: ObjectStore | None = None) -> ReleaseVerification:
    """Re-read every object and compare its SHA-256 with `_SUCCESS.json`."""
    s = _store(store)
    success = _success_or_404(s, dataset, version)
    success_key = keys.release_success_key(dataset, version)
    listed = {o.key for o in s.list_objects(keys.release_prefix(dataset, version))} - {success_key}
    expected = {o.key: o.sha256 for o in success.objects}
    mismatches = []
    for key in sorted(expected.keys() & listed):
        actual = s.sha256_of(key)
        if actual != expected[key]:
            mismatches.append(ChecksumMismatch(key=key, expected=expected[key], actual=actual))
    missing = sorted(expected.keys() - listed)
    unexpected = sorted(listed - expected.keys())
    return ReleaseVerification(ok=not (mismatches or missing or unexpected),
                               checked=len(expected.keys() & listed), mismatches=mismatches,
                               missing=missing, unexpected=unexpected)
