from fastapi import APIRouter

from app.service.model_info import model_info
from app.types import ModelInfo

router = APIRouter()


@router.get("/model", response_model=ModelInfo)
def get_model():
    """The active generator (cosmos or stub), why it was chosen, and every pin."""
    return model_info()
