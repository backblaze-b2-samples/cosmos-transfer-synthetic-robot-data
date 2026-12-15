"""HTTP surface of the pipeline, the explorer guard and the pinned registry."""

import re

import pytest

from app.config import settings
from app.config.cosmos import COSMOS_CODE_COMMIT, HF_PINS, PINNED_COMPONENTS
from app.repo import b2_client, generators
from app.service import files as files_service

HEX40 = re.compile(r"^[0-9a-f]{40}$")


@pytest.mark.asyncio
async def test_run_and_release_routes(client, seeded):
    body = {"name": "first-run", "robot": "arm-1", "session": "s1",
            "source_keys": [seeded[0].key], "variations": [{"prompt": "warm light", "seed": 2025}]}
    created = await client.post("/runs", json=body)
    assert created.status_code == 202
    run_id = created.json()["run_id"]
    detail = (await client.get(f"/runs/{run_id}")).json()
    assert detail["status"] == "complete" and len(detail["entries"]) == 1
    assert [r["run_id"] for r in (await client.get("/runs")).json()] == [run_id]

    published = await client.post("/releases", json={"dataset": "ds", "run_id": run_id})
    assert published.status_code == 201 and published.json()["version"] == 1
    assert (await client.get("/releases/ds/v1")).json()["success"]["object_count"] == 3
    assert (await client.post("/releases/ds/v1/verify")).json()["ok"] is True
    assert (await client.delete(f"/runs/{run_id}")).status_code == 409
    assert (await client.get("/releases/ds/v9")).status_code == 404


@pytest.mark.asyncio
async def test_run_validation(client, seeded):
    base = {"robot": "arm-1", "session": "s1", "variations": [{"prompt": "p", "seed": 1}]}
    other = await client.post("/runs", json={**base, "source_keys": ["robot-data/capture/x/y/z.mp4"]})
    assert other.status_code == 400
    too_many = await client.post("/runs", json={**base, "source_keys": [seeded[0].key],
                                                "variations": [{"prompt": "p", "seed": 1}] * 5})
    assert too_many.status_code == 422
    assert (await client.get("/runs/not-a-run")).status_code == 404


@pytest.mark.asyncio
async def test_captures_and_model(client, seeded):
    caps = (await client.get("/captures", params={"robot": "arm-1"})).json()
    assert [c["name"] for c in caps] == ["a.mp4", "b.mp4"] and caps[0]["sha256"]
    model = (await client.get("/model")).json()
    assert model["generator"] == "stub" and model["guardrails_enabled"] is True
    assert model["preset"]["edge"]["preset_edge_threshold"] == "medium"


@pytest.mark.asyncio
@pytest.mark.parametrize("key, status", [
    ("robot-data/synthetic/r/clips/c.mp4", 409),
    ("robot-data/releases/ds/v1/_SUCCESS.json", 409),
    ("robot-data/capture/a/b/c.mp4", 200),
])
async def test_explorer_delete_guard(client, monkeypatch, key, status):
    monkeypatch.setattr(settings, "data_prefix", "robot-data/")
    monkeypatch.setattr(files_service, "delete_file", lambda key: None)
    assert (await client.delete(f"/files/{key}")).status_code == status
    assert (await client.delete("/files-by-key", params={"key": key})).status_code == status


def test_pinned_registry():
    assert HEX40.match(COSMOS_CODE_COMMIT)
    for component in PINNED_COMPONENTS:
        assert HEX40.match(component.revision), component.name
        assert component.license and component.role
    licenses = {p.repo: p.license for p in HF_PINS}
    assert licenses["nvidia/Cosmos-Transfer2.5-2B"] == "NVIDIA Open Model License"
    assert licenses["google/siglip2-so400m-patch16-naflex"] == "Apache-2.0"
    assert {p.repo for p in HF_PINS if not p.pinned_upstream} == {
        "Qwen/Qwen3Guard-Gen-0.6B", "google/siglip-so400m-patch14-384",
        "google/siglip2-so400m-patch16-naflex"}


def test_s3_client_user_agent_and_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "b2_region", "region-under-test")
    b2_client.get_s3_client.cache_clear()
    client = b2_client.get_s3_client()
    assert client.meta.config.user_agent_extra == "b2ai-cosmos-synthetic-data-releases"
    assert client.meta.endpoint_url == "https://s3.region-under-test.backblazeb2.com"


def test_auto_selects_stub_without_cuda(monkeypatch):
    monkeypatch.setattr(settings, "generator", "auto")
    monkeypatch.setattr(settings, "cosmos_transfer_dir", "/opt/ct25")
    monkeypatch.setattr(generators.cosmos_preflight, "detect_cuda", lambda: (False, "no GPU"))
    gen, reason = generators.select_generator()
    assert gen.kind == "stub" and "CUDA-only" in reason
    monkeypatch.setattr(generators.cosmos_preflight, "detect_cuda", lambda: (True, "A100"))
    assert generators.select_generator()[0].kind == "cosmos"
    monkeypatch.setattr(settings, "cosmos_transfer_dir", "")
    assert generators.select_generator()[0].kind == "stub"


@pytest.mark.parametrize("choice, commit", [("stub", "stub-v1"), ("cosmos", COSMOS_CODE_COMMIT)])
def test_model_info_reports_the_active_generators_code(monkeypatch, choice, commit):
    """The preset card shows these pins: a stub process must not claim the Cosmos commit."""
    from app.service.model_info import model_info

    monkeypatch.setattr(settings, "generator", choice)
    info = model_info()
    assert info.generator == choice
    assert info.code_commit == commit
