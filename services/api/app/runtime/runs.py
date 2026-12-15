from fastapi import APIRouter

from app.runtime.http_errors import call
from app.service import runs
from app.types import CreateRunRequest, DeleteRunResponse, RunRecord, RunSummary

router = APIRouter()


@router.post("/runs", response_model=RunRecord, status_code=202)
def create_run(req: CreateRunRequest):
    """Queue a run: every source clip times every variation, one GPU job at a time."""
    return call(lambda: runs.create_run(req))


@router.get("/runs", response_model=list[RunSummary])
def list_runs():
    return call(runs.list_runs)


@router.get("/runs/{run_id}", response_model=RunRecord)
def get_run(run_id: str):
    return call(lambda: runs.get_run(run_id))


@router.delete("/runs/{run_id}", response_model=DeleteRunResponse)
def delete_run(run_id: str):
    """Delete an unpublished, finished run (409 while it runs or once published)."""
    return call(lambda: runs.delete_run(run_id))


@router.post("/runs/{run_id}/entries/{clip_id}/replay", response_model=RunRecord, status_code=202)
def replay_entry(run_id: str, clip_id: str):
    """Re-run one manifest entry with the same source, control, prompts, seed and preset."""
    return call(lambda: runs.replay_entry(run_id, clip_id))
