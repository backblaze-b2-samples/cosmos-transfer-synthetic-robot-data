from fastapi import APIRouter

from app.runtime.http_errors import call
from app.service.captures import list_captures
from app.types import CaptureClip

router = APIRouter()


# Sync `def`: blocking boto3 calls run in Starlette's threadpool.
@router.get("/captures", response_model=list[CaptureClip])
def get_captures(robot: str | None = None, session: str | None = None):
    """Capture clips under `<DATA_PREFIX>capture/`, with their recorded checksum and license."""
    return call(lambda: list_captures(robot, session))
