"""Test doubles: an in-memory ObjectStore and tiny real MP4s."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from app.repo.object_store import ListedObject, ObjectHead, StoreError
from app.repo.video import run_ffmpeg


class MemoryObjectStore:
    """ObjectStore in a dict. `writes` records every put/copy key in order."""

    def __init__(self):
        self.objects: dict[str, tuple[bytes, dict[str, str], str]] = {}
        self.writes: list[str] = []

    def put_bytes(self, key, data, content_type, metadata=None):
        self.objects[key] = (bytes(data), dict(metadata or {}), content_type)
        self.writes.append(key)

    def put_file(self, key, path, content_type, metadata=None):
        self.put_bytes(key, Path(path).read_bytes(), content_type, metadata)

    def get_bytes(self, key):
        if key not in self.objects:
            raise StoreError(f"missing {key}")
        return self.objects[key][0]

    def download(self, key, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(self.get_bytes(key))

    def sha256_of(self, key):
        return hashlib.sha256(self.get_bytes(key)).hexdigest()

    def head(self, key):
        if key not in self.objects:
            return None
        data, meta, ctype = self.objects[key]
        return ObjectHead(key=key, size_bytes=len(data), metadata=dict(meta), content_type=ctype)

    def list_objects(self, prefix):
        now = datetime.now(UTC)
        return [ListedObject(key=k, size_bytes=len(v[0]), last_modified=now)
                for k, v in sorted(self.objects.items()) if k.startswith(prefix)]

    def list_prefixes(self, prefix):
        found = set()
        for k in self.objects:
            if k.startswith(prefix) and "/" in k[len(prefix):]:
                found.add(prefix + k[len(prefix):].split("/", 1)[0] + "/")
        return sorted(found)

    def copy(self, src, dst):
        data, meta, ctype = self.objects[src]
        self.objects[dst] = (data, dict(meta), ctype)
        self.writes.append(dst)

    def delete(self, key):
        self.objects.pop(key, None)

    def presign_get(self, key):
        return f"https://example.invalid/{key}"


def tiny_clip(path: Path, *, seconds: float = 0.5, size: str = "64x48", rate: int = 16) -> Path:
    """A real H.264 MP4 from ffmpeg's testsrc2 source."""
    path.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(["-v", "error", "-y", "-f", "lavfi", "-i",
                f"testsrc2=size={size}:rate={rate}:duration={seconds}",
                "-pix_fmt", "yuv420p", "-c:v", "libx264", str(path)])
    return path
