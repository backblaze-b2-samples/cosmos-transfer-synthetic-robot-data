"""Run progress persisted while a run works: stage start time and clip i of N.

On a GPU, Generating takes about 20 minutes per clip; the run page reads these
fields (polling run.json) to show elapsed time and which clip is being made.
"""

from app.repo import run_store
from app.service import runs
from tests.test_pipeline_releases import request


def test_running_record_carries_stage_start_and_clip_counter(seeded, memstore, monkeypatch):
    saved = []
    real_save = run_store.save_record

    def spy(store, record):
        saved.append(record)
        real_save(store, record)

    monkeypatch.setattr(run_store, "save_record", spy)
    record = runs.create_run(request(seeded, n_sources=2, seeds=(1,)))
    assert record.status == "complete", record.error

    generating = [r for r in saved if r.status == "generating"]
    assert generating and all(r.clips_total == 2 for r in generating)
    assert [r.clips_started for r in generating] == [0, 1, 2]
    # Each stage records when it started, so the UI can show per-stage elapsed time.
    starts = {r.status: r.stage_started_at for r in saved if r.status != "queued"}
    assert all(starts[s] is not None for s in ("staging", "controls", "generating", "labeling"))
    assert starts["staging"] <= starts["controls"] <= starts["generating"] <= starts["labeling"]
