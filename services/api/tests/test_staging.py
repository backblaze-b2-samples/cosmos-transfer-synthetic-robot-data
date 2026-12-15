"""Staging verifies every capture's SHA-256 before a run may use it."""

import pytest

from app.repo.staging import StagingError, stage_clip


def test_stage_verifies_checksum(seeded, memstore, tmp_path):
    staged = stage_clip(memstore, seeded[0].key, tmp_path / "out")
    assert staged.sha256 == seeded[0].sha256
    assert staged.path.read_bytes() == memstore.get_bytes(seeded[0].key)
    assert staged.license == "CC0-1.0"


def test_corrupted_copy_fails_and_is_removed(seeded, memstore, tmp_path):
    data, meta, ctype = memstore.objects[seeded[0].key]
    memstore.objects[seeded[0].key] = (data[:-10] + b"x" * 10, meta, ctype)
    with pytest.raises(StagingError, match="checksum mismatch"):
        stage_clip(memstore, seeded[0].key, tmp_path / "out")
    assert not list((tmp_path / "out").glob("*"))


def test_missing_sha256_metadata_fails(seeded, memstore, tmp_path):
    data, _, ctype = memstore.objects[seeded[0].key]
    memstore.objects[seeded[0].key] = (data, {}, ctype)
    with pytest.raises(StagingError, match="no recorded sha256"):
        stage_clip(memstore, seeded[0].key, tmp_path / "out")


def test_missing_capture_fails(memstore, tmp_path):
    with pytest.raises(StagingError, match="not found"):
        stage_clip(memstore, "robot-data/capture/a/b/none.mp4", tmp_path)
