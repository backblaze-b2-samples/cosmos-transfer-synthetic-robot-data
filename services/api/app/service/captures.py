"""Robot capture clips under `<DATA_PREFIX>capture/<robot>/<session>/`.

Captures enter B2 only through `seed_capture` (the CLI), which records each
clip's SHA-256, source and license as object metadata. There is no browser
upload: synthetic data enters only through the pipeline.
"""

from pathlib import Path

from app.config.cosmos import (
    FIXTURE_CLIP,
    FIXTURE_LICENSE,
    FIXTURE_MEDIA_BASE,
    FIXTURE_PROMPT,
)
from app.repo import keys
from app.repo.fixtures import download_verified
from app.repo.object_store import ObjectStore, get_object_store
from app.repo.staging import file_sha256
from app.service.errors import InvalidInputError
from app.types import CaptureClip


def _store(store: ObjectStore | None) -> ObjectStore:
    return store or get_object_store()


def list_captures(robot: str | None = None, session: str | None = None, *,
                  store: ObjectStore | None = None) -> list[CaptureClip]:
    s = _store(store)
    if (robot and not keys.is_slug(robot)) or (session and not keys.is_slug(session)):
        raise InvalidInputError("robot and session must match ^[a-z0-9][a-z0-9-]{0,62}$")
    out = []
    for obj in s.list_objects(keys.capture_prefix(robot, session if robot else None)):
        parsed = keys.parse_capture_key(obj.key)
        if parsed is None or not obj.key.endswith(".mp4"):
            continue
        if session and parsed[1] != session:
            continue
        head = s.head(obj.key)
        meta = head.metadata if head else {}
        out.append(CaptureClip(key=obj.key, robot=parsed[0], session=parsed[1], name=parsed[2],
                               size_bytes=obj.size_bytes, sha256=meta.get("sha256"),
                               license=meta.get("license"), source=meta.get("source")))
    return sorted(out, key=lambda c: c.key)


def seed_capture(path: Path, robot: str, session: str, *, source: str, license: str,
                 name: str | None = None, content_type: str = "video/mp4",
                 store: ObjectStore | None = None) -> CaptureClip:
    """Upload a local clip as a capture, recording its SHA-256 as metadata."""
    s = _store(store)
    if not keys.is_slug(robot) or not keys.is_slug(session):
        raise InvalidInputError("robot and session must match ^[a-z0-9][a-z0-9-]{0,62}$")
    key = keys.capture_key(robot, session, name or path.name)
    sha = file_sha256(path)
    s.put_file(key, path, content_type, {"sha256": sha, "source": source, "license": license})
    return CaptureClip(key=key, robot=robot, session=session, name=name or path.name,
                       size_bytes=path.stat().st_size, sha256=sha, license=license, source=source)


def fetch_fixtures(robot: str, session: str, work_dir: Path, *,
                   store: ObjectStore | None = None) -> list[CaptureClip]:
    """Download the pinned fixture clip and prompt, verify, and seed them."""
    out = []
    for fixture in (FIXTURE_CLIP, FIXTURE_PROMPT):
        local = download_verified(FIXTURE_MEDIA_BASE + fixture.path, fixture.sha256,
                                  work_dir / Path(fixture.path).name)
        source = FIXTURE_MEDIA_BASE + fixture.path
        ctype = "video/mp4" if local.suffix == ".mp4" else "text/plain; charset=utf-8"
        out.append(seed_capture(local, robot, session, source=source, license=FIXTURE_LICENSE,
                                content_type=ctype, store=store))
    return out


def fixture_prompt(work_dir: Path) -> str:
    """The upstream prompt that ships with the fixture clip."""
    local = download_verified(FIXTURE_MEDIA_BASE + FIXTURE_PROMPT.path, FIXTURE_PROMPT.sha256,
                              work_dir / Path(FIXTURE_PROMPT.path).name)
    return local.read_text().strip()
