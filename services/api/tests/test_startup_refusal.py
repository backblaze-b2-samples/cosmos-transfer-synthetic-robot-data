"""The API refuses to start while COSMOS_SMOKE is set, in every generator mode."""

import pytest

from app.config import settings
from main import app, lifespan


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(settings, "b2_application_key_id", "test-key-id")
    monkeypatch.setattr(settings, "b2_application_key", "test-application-key")
    monkeypatch.setattr(settings, "b2_bucket_name", "test-bucket")
    monkeypatch.setattr(settings, "b2_region", "test-region")
    monkeypatch.setattr(settings, "warm_list_cache_on_startup", False)


@pytest.mark.asyncio
@pytest.mark.parametrize("generator", ["auto", "stub", "cosmos"])
async def test_startup_refused_when_cosmos_smoke_is_set(configured, monkeypatch, generator):
    monkeypatch.setattr(settings, "generator", generator)
    monkeypatch.setenv("COSMOS_SMOKE", "1")
    with pytest.raises(RuntimeError, match="COSMOS_SMOKE is set"):
        async with lifespan(app):
            pass


@pytest.mark.asyncio
async def test_startup_proceeds_when_cosmos_smoke_is_unset(configured, monkeypatch):
    monkeypatch.delenv("COSMOS_SMOKE", raising=False)
    async with lifespan(app):
        pass
