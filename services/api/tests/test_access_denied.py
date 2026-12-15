"""A wrongly scoped B2 key yields a message that names the operation, the
refused key prefix and the setup guide, in HTTP responses and failed runs."""

import pytest
from botocore.exceptions import ClientError

from app.config import settings
from app.repo import keys, object_store
from app.repo.object_store import B2ObjectStore, access_denied_message
from app.service import runs
from tests.fakes import MemoryObjectStore
from tests.test_pipeline_releases import request


def _client_error(code: str, status: int, operation: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": "refused"},
                        "ResponseMetadata": {"HTTPStatusCode": status}}, operation)


class RefusingS3:
    """boto3 S3 client stand-in that rejects every call with one error."""

    def __init__(self, code: str = "AccessDenied", status: int = 403):
        self.code, self.status = code, status

    def __getattr__(self, name):
        def call(**kwargs):
            raise _client_error(self.code, self.status, name)
        return call


@pytest.fixture
def refusing_b2(monkeypatch):
    def install(code: str = "AccessDenied", status: int = 403):
        monkeypatch.setattr(object_store, "get_s3_client", lambda: RefusingS3(code, status))
        monkeypatch.setattr(settings, "b2_bucket_name", "test-bucket")
        monkeypatch.setattr(settings, "data_prefix", "robot-data/")
    return install


@pytest.mark.asyncio
async def test_route_names_operation_prefix_and_setup_guide_on_access_denied(client, refusing_b2):
    refusing_b2()
    object_store.set_object_store(B2ObjectStore())
    try:
        resp = await client.get("/captures")
    finally:
        object_store.set_object_store(None)
    assert resp.status_code == 502
    assert resp.json()["detail"] == access_denied_message("list", "robot-data/capture/")
    assert "docs/setup-b2.md" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_other_storage_errors_stay_generic(client, refusing_b2):
    refusing_b2("InternalError", 500)
    object_store.set_object_store(B2ObjectStore())
    try:
        resp = await client.get("/captures")
    finally:
        object_store.set_object_store(None)
    assert resp.status_code == 502 and resp.json()["detail"] == "Storage request failed"


class DeniedControls(MemoryObjectStore):
    """In-memory store whose writes under `controls/` go to a refusing B2 client."""

    def put_file(self, key, path, content_type, metadata=None):
        if "/controls/" in key:
            return B2ObjectStore().put_file(key, path, content_type, metadata)
        return super().put_file(key, path, content_type, metadata)


def test_failed_run_error_names_operation_prefix_and_setup_guide(seeded, memstore, refusing_b2):
    refusing_b2()
    store = DeniedControls()
    store.objects = memstore.objects  # same seeded captures
    record = runs.create_run(request(seeded), store=store)
    assert record.status == "failed"
    controls_prefix = keys.run_prefix(record.run_id) + "controls/"
    assert record.error == access_denied_message("put", controls_prefix)
    assert "docs/setup-b2.md" in record.error
