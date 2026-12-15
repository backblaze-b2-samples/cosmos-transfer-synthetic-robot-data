"""Live self-test against a real B2 bucket with the stub generator.

Opt-in: `pnpm test:live` (sets RUN_LIVE_B2_TESTS=1). Everything is written under
a unique `selftest-<id>` robot and dataset, and cleanup deletes only those keys.
"""

import os
import re
import secrets
from pathlib import Path

import pytest

from app.config import settings
from app.repo import b2_client, keys
from app.repo.mp4_labels import has_required_labels, read_labels
from app.repo.object_store import B2ObjectStore, set_object_store
from app.repo.staging import StagingError, stage_clip
from app.repo.video import run_ffmpeg
from app.service import captures, jobs, releases, runs
from app.service.errors import ConflictError
from app.service.manifest import missing_lineage
from app.types import CreateRunRequest, PublishReleaseRequest, Variation

pytestmark = pytest.mark.live


@pytest.fixture
def live(tmp_path, monkeypatch):
    if os.environ.get("RUN_LIVE_B2_TESTS") != "1":
        pytest.skip("set RUN_LIVE_B2_TESTS=1 (pnpm test:live) to write to a real B2 bucket")
    if not (settings.b2_application_key_id and settings.b2_bucket_name and settings.b2_region):
        pytest.skip("B2_* settings are not configured")
    monkeypatch.setattr(settings, "generator", "stub")
    monkeypatch.setattr(settings, "staging_dir", str(tmp_path / "staging"))
    store = B2ObjectStore()
    set_object_store(store)
    jobs.set_inline(True)
    tag = f"selftest-{secrets.token_hex(4)}"
    run_ids: list[str] = []
    yield store, tag, run_ids
    jobs.set_inline(False)
    set_object_store(None)
    doomed = [keys.capture_prefix(tag), keys.dataset_prefix(tag),
              keys.dataset_prefix(f"{tag}-tamper"), *[keys.run_prefix(r) for r in run_ids]]
    for prefix in doomed:
        # Only this test's own prefixes, never the data prefix itself.
        assert prefix.startswith(keys.root()) and len(prefix) > len(keys.root()) + 10
        for obj in store.list_objects(prefix):
            store.delete(obj.key)


def clip(path: Path, rate: int) -> Path:
    run_ffmpeg(["-v", "error", "-y", "-f", "lavfi", "-i",
                f"testsrc2=size=128x96:rate={rate}:duration=1", "-pix_fmt", "yuv420p",
                "-c:v", "libx264", str(path)])
    return path


def test_stub_pipeline_end_to_end(live, tmp_path):
    store, tag, run_ids = live
    # 1. Seed two tiny clips; staging verifies them, and refuses bad ones.
    seeded = [captures.seed_capture(clip(tmp_path / f"c{i}.mp4", 12 + i), tag, "s1",
                                    source="ffmpeg testsrc2", license="CC0-1.0")
              for i in (1, 2)]
    for c in seeded:
        assert stage_clip(store, c.key, tmp_path / "stage").sha256 == c.sha256
    bad = keys.capture_key(tag, "s1", "nosum.mp4")
    store.put_file(bad, tmp_path / "c1.mp4", "video/mp4", {})
    with pytest.raises(StagingError):
        stage_clip(store, bad, tmp_path / "stage")
    store.put_file(bad, tmp_path / "c1.mp4", "video/mp4", {"sha256": "0" * 64})
    with pytest.raises(StagingError, match="checksum mismatch"):
        stage_clip(store, bad, tmp_path / "stage")
    store.delete(bad)

    # 2-3. Run with two variations: controls stored, lineage complete, labels in the MP4.
    req = CreateRunRequest(name="selftest", robot=tag, session="s1",
                           source_keys=[c.key for c in seeded],
                           variations=[Variation(prompt="warm light", seed=1),
                                       Variation(prompt="cool light", seed=2)])
    run = runs.create_run(req)
    run_ids.append(run.run_id)
    assert run.status == "complete", run.error
    assert len(run.entries) == 4
    for e in run.entries:
        assert missing_lineage(e) == []
        assert store.sha256_of(e.controls[0].key) == e.controls[0].sha256
        local = tmp_path / f"{e.clip_id}.mp4"
        store.download(e.output_key, local)
        tags = read_labels(local)
        assert has_required_labels(tags) and tags["ai_generated"] == "true"

    # 4. Publish v1, _SUCCESS.json covers everything; v2 for another run.
    rel = releases.publish(PublishReleaseRequest(dataset=tag, run_id=run.run_id))
    assert rel.version == 1
    listed = {o.key for o in store.list_objects(rel.prefix)}
    success_key = keys.release_success_key(tag, 1)
    assert success_key in listed
    assert {o.key for o in rel.success.objects} == listed - {success_key}
    assert releases.verify_release(tag, 1).ok
    other = runs.create_run(req.model_copy(update={"source_keys": [seeded[0].key]}))
    run_ids.append(other.run_id)
    assert releases.publish(PublishReleaseRequest(dataset=tag, run_id=other.run_id)).version == 2
    with pytest.raises(ConflictError):
        releases.publish(PublishReleaseRequest(dataset=tag, run_id=run.run_id))

    # 5. A tampered copy in a throwaway release is reported.
    tamper = f"{tag}-tamper"
    for obj in rel.success.objects:
        store.copy(obj.key, obj.key.replace(rel.prefix, keys.release_prefix(tamper, 1)))
    success = rel.success.model_copy(update={"dataset": tamper, "objects": [
        o.model_copy(update={"key": o.key.replace(rel.prefix, keys.release_prefix(tamper, 1))})
        for o in rel.success.objects]})
    store.put_bytes(keys.release_success_key(tamper, 1), success.model_dump_json().encode(),
                    "application/json")
    victim = success.objects[0].key
    store.put_bytes(victim, b"tampered", "video/mp4")
    result = releases.verify_release(tamper, 1)
    assert not result.ok and [m.key for m in result.mismatches] == [victim]

    # 6. Replay copies the settings and, for the stub, reproduces the stream.
    original = run.entries[0]
    replay = runs.replay_entry(run.run_id, original.clip_id)
    run_ids.append(replay.run_id)
    assert replay.status == "complete", replay.error
    assert replay.replay_of == f"{run.run_id}/{original.clip_id}"
    assert replay.entries[0].seed == original.seed
    assert replay.replay_comparison.output_sha256_matches is True

    # 7. B2 standards on the live client.
    client = b2_client.get_s3_client()
    assert client.meta.config.user_agent_extra == "b2ai-cosmos-synthetic-data-releases"
    assert client.meta.endpoint_url == f"https://s3.{settings.b2_region}.backblazeb2.com"
    assert re.fullmatch(r"[a-z]+-[a-z]+-\d{3}", settings.b2_region)
