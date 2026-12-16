"""End-to-end pipeline, releases and replay over the in-memory store."""

import pytest

from app.config.cosmos import LOG_PASS_PROMPT, LOG_PASS_VIDEO
from app.repo import keys, release_store, run_store
from app.repo.generators import StubGenerator
from app.repo.mp4_labels import has_required_labels, read_labels
from app.service import releases, runs
from app.service.errors import ConflictError
from app.types import CreateRunRequest, PublishReleaseRequest, Variation


class PassingCosmos(StubGenerator):
    """Behaves like Cosmos: stub frames plus the upstream guardrail pass lines."""

    kind = "cosmos"
    model = "fake/cosmos"
    model_revision = "f" * 40

    def generate(self, jobs, work_dir, on_clip_start=None):
        out = super().generate(jobs, work_dir, on_clip_start)
        out.log_text = "".join(f"Processing sample {j.clip_id}\n{LOG_PASS_PROMPT}\n"
                               f"{LOG_PASS_VIDEO}\n" for j in jobs)
        return out


class BlockedCosmos(PassingCosmos):
    def generate(self, jobs, work_dir, on_clip_start=None):
        out = super().generate(jobs, work_dir, on_clip_start)
        out.log_text += "CRITICAL Guardrail blocked generation. Video\n"
        out.exit_code = 1
        return out


class VideoBlockedCosmos(PassingCosmos):
    """The second variation passes its prompt checks, then the video guardrail blocks it."""

    def generate(self, jobs, work_dir, on_clip_start=None):
        out = super().generate(jobs, work_dir, on_clip_start)
        out.log_text = (f"Processing sample {jobs[0].clip_id}\n{LOG_PASS_PROMPT}\n{LOG_PASS_VIDEO}\n"
                        f"Processing sample {jobs[1].clip_id}\n{LOG_PASS_PROMPT}\n"
                        "Exception: Guardrail blocked video2world generation.\n")
        out.exit_code = 1
        return out


def request(seeded, n_sources=1, seeds=(1, 2)) -> CreateRunRequest:
    return CreateRunRequest(name="t", robot="arm-1", session="s1",
                            source_keys=[c.key for c in seeded[:n_sources]],
                            variations=[Variation(prompt=f"p{s}", seed=s) for s in seeds])


def test_stub_run_completes_with_full_lineage(seeded, memstore, tmp_path):
    record = runs.create_run(request(seeded, n_sources=2))
    assert record.status == "complete", record.error
    assert len(record.entries) == 4
    for e in record.entries:
        assert e.guardrail == "not-applicable-stub" and e.synthetic is True
        control = e.controls[0]
        assert memstore.sha256_of(control.key) == control.sha256
        assert memstore.sha256_of(e.output_key) == e.output_sha256
        local = tmp_path / f"{e.clip_id}.mp4"
        memstore.download(e.output_key, local)
        assert has_required_labels(read_labels(local))
    manifest = run_store.parse_manifest(memstore.get_bytes(keys.run_manifest_key(record.run_id)))
    assert [m.clip_id for m in manifest] == [e.clip_id for e in record.entries]
    controls = [k for k in memstore.objects if "/controls/" in k]
    assert len(controls) == 2  # one per source, shared by its variations


def test_cosmos_like_run_records_passed(seeded, memstore):
    record = runs.create_run(request(seeded), generator=PassingCosmos())
    assert record.status == "complete", record.error
    assert {e.guardrail for e in record.entries} == {"passed"}


def test_video_block_of_one_variation_names_it_and_fails_the_whole_run(seeded, memstore):
    record = runs.create_run(request(seeded, seeds=(1, 2)), generator=VideoBlockedCosmos())
    assert record.status == "failed"
    assert 'the video guardrail blocked clip ' in record.error
    assert '(seed 2, prompt "p2")' in record.error and "seed 1" not in record.error
    assert "(its prompt passed)" in record.error
    assert not [k for k in memstore.objects if k.startswith(keys.run_prefix(record.run_id) + "clips/")]


def test_guardrail_block_fails_run_before_any_clip_is_written(seeded, memstore):
    record = runs.create_run(request(seeded), generator=BlockedCosmos())
    assert record.status == "failed" and "guardrail gate failed" in record.error
    prefix = keys.run_prefix(record.run_id)
    assert not [k for k in memstore.objects if k.startswith(prefix + "clips/")]
    assert keys.run_manifest_key(record.run_id) not in memstore.objects
    assert b"Guardrail blocked" in memstore.get_bytes(keys.run_log_key(record.run_id))
    with pytest.raises(ConflictError):
        releases.publish(PublishReleaseRequest(dataset="ds", run_id=record.run_id))


def test_staging_failure_fails_run(seeded, memstore):
    data, _, ctype = memstore.objects[seeded[0].key]
    memstore.objects[seeded[0].key] = (data, {}, ctype)
    record = runs.create_run(request(seeded))
    assert record.status == "failed" and "sha256" in record.error


def test_publish_verify_and_versions(seeded, memstore):
    first = runs.create_run(request(seeded))
    rel = releases.publish(PublishReleaseRequest(dataset="ds", run_id=first.run_id))
    assert rel.version == 1
    assert memstore.writes[-2] == keys.release_success_key("ds", 1)  # then run.json update
    listed = {o.key for o in memstore.list_objects(rel.prefix)} - {keys.release_success_key("ds", 1)}
    assert {o.key for o in rel.success.objects} == listed
    assert all(e.run_output_key and e.output_key.startswith(rel.prefix) for e in rel.entries)
    assert releases.verify_release("ds", 1).ok

    second = runs.create_run(request(seeded, seeds=(9,)))
    assert releases.publish(PublishReleaseRequest(dataset="ds", run_id=second.run_id)).version == 2
    assert [r.version for r in releases.list_releases("ds")] == [1, 2]
    with pytest.raises(ConflictError, match="already published"):
        releases.publish(PublishReleaseRequest(dataset="other", run_id=first.run_id))


def test_existing_prefix_is_refused(seeded, memstore, monkeypatch):
    run = runs.create_run(request(seeded))
    memstore.put_bytes(keys.release_prefix("ds", 1) + "stray.txt", b"x", "text/plain")
    monkeypatch.setattr(release_store, "next_version", lambda store, dataset: 1)
    with pytest.raises(ConflictError, match="already has objects"):
        releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))


def test_verify_reports_tampering_and_incomplete_releases(seeded, memstore):
    run = runs.create_run(request(seeded))
    rel = releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))
    clip = rel.entries[0].output_key
    data, meta, ctype = memstore.objects[clip]
    memstore.objects[clip] = (data + b"tamper", meta, ctype)
    memstore.put_bytes(rel.prefix + "extra.bin", b"x", "application/octet-stream")
    result = releases.verify_release("ds", 1)
    assert not result.ok and [m.key for m in result.mismatches] == [clip]
    assert result.unexpected == [rel.prefix + "extra.bin"]

    memstore.put_bytes(keys.release_prefix("half", 1) + "clips/x.mp4", b"x", "video/mp4")
    (summary,) = releases.list_releases("half")
    assert summary.complete is False


def test_verify_fails_on_an_extra_object_alone(seeded, memstore):
    run = runs.create_run(request(seeded))
    rel = releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))
    memstore.put_bytes(rel.prefix + "extra.bin", b"x", "application/octet-stream")
    result = releases.verify_release("ds", 1)
    assert result.ok is False
    assert result.unexpected == [rel.prefix + "extra.bin"]
    assert result.mismatches == [] and result.missing == []


def test_verify_fails_on_a_deleted_object_alone(seeded, memstore):
    run = runs.create_run(request(seeded))
    rel = releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))
    gone = rel.entries[0].output_key
    memstore.delete(gone)
    result = releases.verify_release("ds", 1)
    assert result.ok is False
    assert result.missing == [gone]
    assert result.mismatches == [] and result.unexpected == []


def test_delete_rules(seeded, memstore):
    run = runs.create_run(request(seeded))
    releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))
    with pytest.raises(ConflictError, match="published"):
        runs.delete_run(run.run_id)
    other = runs.create_run(request(seeded, seeds=(5,)))
    deleted = runs.delete_run(other.run_id).deleted_keys
    assert deleted and not [k for k in memstore.objects if k.startswith(keys.run_prefix(other.run_id))]


def test_interrupted_run_is_reported_failed(seeded, memstore):
    run = runs.create_run(request(seeded))
    run_store.save_record(memstore, run.model_copy(update={"status": "generating"}))
    assert runs.get_run(run.run_id).status == "failed"


def test_replay_copies_settings_and_matches_for_stub(seeded, memstore):
    run = runs.create_run(request(seeded, seeds=(42,)))
    original = run.entries[0]
    replay = runs.replay_entry(run.run_id, original.clip_id)
    assert replay.status == "complete", replay.error
    assert replay.replay_of == f"{run.run_id}/{original.clip_id}"
    (entry,) = replay.entries
    assert (entry.source_key, entry.prompt, entry.negative_prompt, entry.seed) == (
        original.source_key, original.prompt, original.negative_prompt, original.seed)
    assert entry.controls[0].sha256 == original.controls[0].sha256
    assert replay.replay_comparison.output_sha256_matches is True
    assert replay.replay_comparison.mean_abs_pixel_diff == 0.0


def test_replay_refused_for_other_model_revision(seeded, memstore):
    run = runs.create_run(request(seeded))
    with pytest.raises(ConflictError, match=r"model revision|generated by"):
        runs.replay_entry(run.run_id, run.entries[0].clip_id, generator=PassingCosmos())


def test_cosmos_release_success_carries_the_attribution(seeded, memstore):
    # The NVIDIA Open Model License attribution travels with the released data,
    # and the checksum coverage of _SUCCESS.json is unchanged by it.
    run = runs.create_run(request(seeded), generator=PassingCosmos())
    rel = releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))
    stored = release_store.read_success(memstore, "ds", 1)
    assert stored.attribution == "Built on NVIDIA Cosmos" == rel.success.attribution
    listed = {o.key for o in memstore.list_objects(rel.prefix)} - {keys.release_success_key("ds", 1)}
    assert {o.key for o in stored.objects} == listed
    assert releases.verify_release("ds", 1).ok


def test_stub_release_success_has_no_attribution(seeded, memstore):
    run = runs.create_run(request(seeded))
    rel = releases.publish(PublishReleaseRequest(dataset="ds", run_id=run.run_id))
    assert rel.success.attribution is None
