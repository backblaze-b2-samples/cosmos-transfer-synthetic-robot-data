"""Download fixture files over HTTPS and verify their pinned SHA-256."""

import os
import urllib.request
from pathlib import Path

from app.repo.staging import StagingError, verify_local

_TIMEOUT = 120


def download_verified(url: str, expected_sha256: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "cosmos-transfer-synthetic-robot-data"})
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp, open(partial, "wb") as fh:
        while chunk := resp.read(1024 * 1024):
            fh.write(chunk)
    try:
        verify_local(partial, expected_sha256)
    except StagingError:
        partial.unlink(missing_ok=True)
        raise
    os.replace(partial, dest)
    return dest
