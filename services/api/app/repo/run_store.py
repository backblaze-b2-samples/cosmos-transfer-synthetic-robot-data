"""Run records, manifests and logs as plain objects under `synthetic/<run>/`.

B2 is the only store: `run.json` is the run record (status, inputs, entries),
`manifest.jsonl` holds one lineage entry per generated clip, and the
generation log sits under `logs/`. No database.
"""

import json

from app.repo import keys
from app.repo.object_store import ObjectStore
from app.types import ManifestEntry, RunRecord

JSON = "application/json"
JSONL = "application/x-ndjson"


def save_record(store: ObjectStore, record: RunRecord) -> None:
    store.put_bytes(keys.run_record_key(record.run_id),
                    record.model_dump_json(indent=2).encode(), JSON)


def load_record(store: ObjectStore, run_id: str) -> RunRecord | None:
    key = keys.run_record_key(run_id)
    if store.head(key) is None:
        return None
    return RunRecord.model_validate_json(store.get_bytes(key))


def list_run_ids(store: ObjectStore) -> list[str]:
    """Run id prefixes under `synthetic/`, newest first.

    One delimited listing (one prefix per run) instead of listing every clip and
    control; a prefix without `run.json` reads back as None in `load_record`.
    """
    root = keys.synthetic_root()
    ids = [p[len(root):].rstrip("/") for p in store.list_prefixes(root)]
    return sorted({i for i in ids if keys.is_run_id(i)}, reverse=True)


def manifest_bytes(entries: list[ManifestEntry]) -> bytes:
    return "".join(e.model_dump_json() + "\n" for e in entries).encode()


def parse_manifest(data: bytes) -> list[ManifestEntry]:
    return [ManifestEntry.model_validate(json.loads(line))
            for line in data.decode().splitlines() if line.strip()]


def save_manifest(store: ObjectStore, run_id: str, entries: list[ManifestEntry]) -> None:
    store.put_bytes(keys.run_manifest_key(run_id), manifest_bytes(entries), JSONL)


def save_log(store: ObjectStore, run_id: str, text: str) -> None:
    store.put_bytes(keys.run_log_key(run_id), text.encode(), "text/plain; charset=utf-8")


def delete_run_objects(store: ObjectStore, run_id: str) -> list[str]:
    """Delete every object under `synthetic/<run>/`; return the keys deleted."""
    deleted = []
    for obj in store.list_objects(keys.run_prefix(run_id)):
        store.delete(obj.key)
        deleted.append(obj.key)
    return sorted(deleted)
