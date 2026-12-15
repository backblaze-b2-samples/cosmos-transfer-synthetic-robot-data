"""Key layout and id patterns."""

import re
from datetime import UTC, datetime

from app.repo import keys


def test_layout_under_data_prefix(memstore):
    assert keys.capture_key("arm-1", "s1", "a.mp4") == "robot-data/capture/arm-1/s1/a.mp4"
    assert keys.run_record_key("R") == "robot-data/synthetic/R/run.json"
    assert keys.run_manifest_key("R") == "robot-data/synthetic/R/manifest.jsonl"
    assert keys.run_log_key("R") == "robot-data/synthetic/R/logs/generation.log"
    assert keys.run_control_key("R", "robot-data/capture/a/b/c.mp4") == (
        "robot-data/synthetic/R/controls/c.edge.mp4")
    assert keys.run_clip_key("R", "C") == "robot-data/synthetic/R/clips/C.mp4"
    assert keys.release_success_key("ds", 3) == "robot-data/releases/ds/v3/_SUCCESS.json"
    assert keys.release_object_key("ds", 2, "robot-data/synthetic/R/clips/C.mp4", "R") == (
        "robot-data/releases/ds/v2/clips/C.mp4")


def test_id_pattern():
    rid = keys.new_id(datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC))
    assert re.fullmatch(r"20260102T030405Z-[0-9a-f]{8}", rid)
    assert keys.is_run_id(rid)
    assert not keys.is_run_id("../etc")


def test_slug_pattern():
    assert keys.is_slug("robot-fabric-synthetic")
    assert not keys.is_slug("-leading")
    assert not keys.is_slug("Upper")
    assert not keys.is_slug("a" * 64)


def test_parse_capture_key(memstore):
    assert keys.parse_capture_key("robot-data/capture/arm-1/s1/a.mp4") == ("arm-1", "s1", "a.mp4")
    assert keys.parse_capture_key("robot-data/capture/arm-1/a.mp4") is None
    assert keys.parse_capture_key("other/capture/arm-1/s1/a.mp4") is None


def test_version_of_and_protection(memstore):
    assert keys.version_of("robot-data/releases/ds/v12/", "ds") == 12
    assert keys.version_of("robot-data/releases/ds/v0/", "ds") is None
    assert keys.version_of("robot-data/releases/ds/latest/", "ds") is None
    assert keys.is_protected("robot-data/synthetic/x/run.json")
    assert keys.is_protected("robot-data/releases/ds/v1/_SUCCESS.json")
    assert not keys.is_protected("robot-data/capture/a/b/c.mp4")
