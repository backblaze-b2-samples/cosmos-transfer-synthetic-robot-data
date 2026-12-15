"""Stage capture clips from B2 to local disk, verified by SHA-256.

A capture's expected checksum is the `sha256` object metadata the seed CLI
recorded when it uploaded the clip. Staging refuses a clip with no recorded
checksum, and deletes the local copy when the downloaded bytes do not match,
so a run never generates from an input it cannot prove.
"""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from app.repo.object_store import ObjectStore

_CHUNK = 1024 * 1024


class StagingError(RuntimeError):
    """A capture could not be staged with a verified checksum."""


@dataclass(frozen=True)
class StagedClip:
    key: str
    path: Path
    sha256: str
    license: str
    source: str


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def verify_local(path: Path, expected: str) -> str:
    """Return the file's SHA-256, raising StagingError when it differs."""
    actual = file_sha256(path)
    if actual != expected.lower():
        raise StagingError(
            f"checksum mismatch for {path.name}: expected {expected}, got {actual}"
        )
    return actual


def stage_clip(store: ObjectStore, key: str, dest_dir: Path) -> StagedClip:
    head = store.head(key)
    if head is None:
        raise StagingError(f"capture not found: {key}")
    expected = head.metadata.get("sha256", "").strip().lower()
    if len(expected) != 64:
        raise StagingError(f"capture has no recorded sha256 metadata: {key}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    final = dest_dir / Path(key).name
    partial = final.with_suffix(final.suffix + ".part")
    store.download(key, partial)
    try:
        verify_local(partial, expected)
    except StagingError:
        partial.unlink(missing_ok=True)
        raise
    os.replace(partial, final)
    return StagedClip(key=key, path=final, sha256=expected,
                      license=head.metadata.get("license", "unknown"),
                      source=head.metadata.get("source", "unknown"))
