"""The Dataset library lists runs and releases with concurrent reads.

Each run costs a HEAD and a GET of its run.json, each release a HEAD and a GET
of its _SUCCESS.json. Read one after another against B2, 13 runs took about
7 s and 6 releases about 3.5 s. These tests make two reads meet at a barrier:
a serial listing can never get the second read in while the first waits, so
it times out and fails.
"""

import threading

from app.repo import release_store, run_store
from app.service import releases, runs
from tests.test_pipeline_releases import request


class BarrierStore:
    """Wraps a store; the first two reads of `suffix` objects must overlap."""

    def __init__(self, inner, suffix):
        self.inner, self.suffix = inner, suffix
        self.barrier = threading.Barrier(2, timeout=2)
        self.waited = 0
        self.lock = threading.Lock()

    def get_bytes(self, key):
        if key.endswith(self.suffix):
            with self.lock:
                self.waited += 1
                mine = self.waited
            if mine <= 2:
                self.barrier.wait()  # BrokenBarrierError when reads are serial
        return self.inner.get_bytes(key)

    def __getattr__(self, name):
        return getattr(self.inner, name)


def test_runs_are_read_concurrently_and_stay_newest_first(seeded, memstore):
    made = [runs.create_run(request(seeded, seeds=(s,))).run_id for s in (1, 2, 3)]
    listed = runs.list_runs(store=BarrierStore(memstore, "/run.json"))
    assert [r.run_id for r in listed] == sorted(made, reverse=True)
    assert run_store.list_run_ids(memstore) == sorted(made, reverse=True)


def test_releases_are_read_concurrently_and_keep_their_order(seeded, memstore):
    from app.types import PublishReleaseRequest

    for s in (1, 2, 3):
        run_id = runs.create_run(request(seeded, seeds=(s,))).run_id
        releases.publish(PublishReleaseRequest(dataset="ds", run_id=run_id))
    listed = releases.list_releases(store=BarrierStore(memstore, "/_SUCCESS.json"))
    assert [(r.dataset, r.version) for r in listed] == [("ds", 1), ("ds", 2), ("ds", 3)]
    assert all(r.complete for r in listed)
    assert release_store.versions(memstore, "ds") == [1, 2, 3]
