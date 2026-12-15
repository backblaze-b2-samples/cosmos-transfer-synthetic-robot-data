"""The bucket key layout, in one place.

    <prefix>capture/<robot>/<session>/<clip>.mp4
    <prefix>synthetic/<run>/run.json | manifest.jsonl | logs/generation.log
    <prefix>synthetic/<run>/controls/<source-stem>.edge.mp4
    <prefix>synthetic/<run>/clips/<clip_id>.mp4
    <prefix>releases/<dataset>/v<N>/{clips/,controls/,manifest.jsonl,_SUCCESS.json}
"""

import re
import secrets
from datetime import UTC, datetime
from pathlib import PurePosixPath

from app.config import settings
from app.types.runs import RUN_ID_PATTERN, SLUG_PATTERN

_SLUG = re.compile(SLUG_PATTERN)
_RUN_ID = re.compile(RUN_ID_PATTERN)
_VERSION_DIR = re.compile(r"^v([1-9][0-9]*)/$")


def is_slug(value: str) -> bool:
    return bool(_SLUG.fullmatch(value))


def is_run_id(value: str) -> bool:
    return bool(_RUN_ID.fullmatch(value))


def new_id(now: datetime | None = None) -> str:
    """`<YYYYMMDDTHHMMSSZ>-<8 hex>`: sortable by time, unique by suffix."""
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{secrets.token_hex(4)}"


def root() -> str:
    prefix = settings.data_prefix
    return prefix if not prefix or prefix.endswith("/") else prefix + "/"


def capture_prefix(robot: str | None = None, session: str | None = None) -> str:
    out = f"{root()}capture/"
    if robot:
        out += f"{robot}/"
        if session:
            out += f"{session}/"
    return out


def capture_key(robot: str, session: str, name: str) -> str:
    return f"{capture_prefix(robot, session)}{name}"


def parse_capture_key(key: str) -> tuple[str, str, str] | None:
    """(robot, session, name) for a capture key, or None for any other key."""
    base = capture_prefix()
    if not key.startswith(base):
        return None
    parts = key[len(base):].split("/")
    if len(parts) != 3 or not is_slug(parts[0]) or not is_slug(parts[1]) or not parts[2]:
        return None
    return parts[0], parts[1], parts[2]


def synthetic_root() -> str:
    return f"{root()}synthetic/"


def releases_root() -> str:
    return f"{root()}releases/"


def run_prefix(run_id: str) -> str:
    return f"{synthetic_root()}{run_id}/"


def run_record_key(run_id: str) -> str:
    return f"{run_prefix(run_id)}run.json"


def run_manifest_key(run_id: str) -> str:
    return f"{run_prefix(run_id)}manifest.jsonl"


def run_log_key(run_id: str) -> str:
    return f"{run_prefix(run_id)}logs/generation.log"


def source_stem(source_key: str) -> str:
    return PurePosixPath(source_key).stem


def control_name(source_key: str) -> str:
    return f"{source_stem(source_key)}.edge.mp4"


def run_control_key(run_id: str, source_key: str) -> str:
    return f"{run_prefix(run_id)}controls/{control_name(source_key)}"


def run_clip_key(run_id: str, clip_id: str) -> str:
    return f"{run_prefix(run_id)}clips/{clip_id}.mp4"


def dataset_prefix(dataset: str) -> str:
    return f"{releases_root()}{dataset}/"


def release_prefix(dataset: str, version: int) -> str:
    return f"{dataset_prefix(dataset)}v{version}/"


def release_success_key(dataset: str, version: int) -> str:
    return f"{release_prefix(dataset, version)}_SUCCESS.json"


def release_manifest_key(dataset: str, version: int) -> str:
    return f"{release_prefix(dataset, version)}manifest.jsonl"


def release_object_key(dataset: str, version: int, run_key: str, run_id: str) -> str:
    """Map a run object (clip or control) to its key inside the release."""
    relative = run_key[len(run_prefix(run_id)):]
    return f"{release_prefix(dataset, version)}{relative}"


def version_of(common_prefix: str, dataset: str) -> int | None:
    """N for a listed `<dataset prefix>v<N>/` common prefix, else None."""
    tail = common_prefix[len(dataset_prefix(dataset)):]
    m = _VERSION_DIR.fullmatch(tail)
    return int(m.group(1)) if m else None


def is_protected(key: str) -> bool:
    """True for lineage objects the bucket explorer must not delete."""
    return key.startswith(synthetic_root()) or key.startswith(releases_root())
