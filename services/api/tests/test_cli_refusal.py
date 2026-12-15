"""The CLI refuses to start on the same conditions as the API (COSMOS_SMOKE set,
B2 variables missing) and turns expected failures into one line that says what
to do next, with a non-zero exit code instead of a traceback."""

import importlib.util
import sys
import urllib.error
from pathlib import Path

import pytest

from app.config import settings
from app.repo import fixtures, object_store
from app.repo.object_store import B2ObjectStore, access_denied_message
from tests.test_access_denied import RefusingS3
from tests.test_b2_required_vars import CONTRACT

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "cosmos_data.py"
B2_VALUES = {"b2_application_key_id": "test-key-id", "b2_application_key": "test-key",
             "b2_bucket_name": "test-bucket", "b2_region": "example-region-000"}


@pytest.fixture
def cli():
    spec = importlib.util.spec_from_file_location("cosmos_data_cli", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop(spec.name, None)


@pytest.fixture
def b2_configured(monkeypatch):
    monkeypatch.delenv("COSMOS_SMOKE", raising=False)
    for attr, value in B2_VALUES.items():
        monkeypatch.setattr(settings, attr, value)


def test_cli_refuses_to_run_when_cosmos_smoke_is_set(cli, b2_configured, monkeypatch, capsys):
    monkeypatch.setenv("COSMOS_SMOKE", "1")
    called = []
    monkeypatch.setattr(cli, "cmd_releases", lambda a: called.append(a) or [])
    assert cli.main(["releases"]) == 1
    assert called == []
    err = capsys.readouterr().err
    assert "COSMOS_SMOKE is set" in err and "restart the API" not in err


def test_cli_runs_when_cosmos_smoke_is_unset(cli, b2_configured, monkeypatch):
    monkeypatch.setattr(cli, "cmd_releases", lambda a: [])
    assert cli.main(["releases"]) == 0


def test_cli_names_missing_b2_variables_before_any_call(cli, b2_configured, monkeypatch, capsys):
    monkeypatch.setattr(settings, "b2_region", "")
    monkeypatch.setattr(settings, "b2_bucket_name", "")
    called = []
    monkeypatch.setattr(cli, "cmd_releases", lambda a: called.append(a) or [])
    assert cli.main(["releases"]) == 1
    assert called == []
    (line,) = capsys.readouterr().err.splitlines()
    assert "B2_BUCKET_NAME" in line and "B2_REGION" in line
    assert ".env" in line and "docs/setup-b2.md" in line


def test_cli_names_placeholder_b2_values(cli, b2_configured, monkeypatch, capsys):
    first = CONTRACT["required"][0]
    monkeypatch.setattr(settings, first["setting"], first["placeholder"])
    assert cli.main(["releases"]) == 1
    (line,) = capsys.readouterr().err.splitlines()
    assert "placeholder" in line and first["env"] in line and "docs/setup-b2.md" in line


def test_cli_access_denied_prints_the_fix_without_a_traceback(
        cli, b2_configured, monkeypatch, capsys):
    monkeypatch.setattr(object_store, "get_s3_client", lambda: RefusingS3())
    monkeypatch.setattr(settings, "data_prefix", "robot-data/")
    object_store.set_object_store(B2ObjectStore())
    try:
        assert cli.main(["releases"]) == 1
    finally:
        object_store.set_object_store(None)
    (line,) = capsys.readouterr().err.splitlines()
    assert line == "error: " + access_denied_message("list", "robot-data/releases/")
    assert "docs/setup-b2.md" in line


def test_cli_network_failure_names_the_next_step(cli, b2_configured, monkeypatch, capsys):
    def offline(*args, **kwargs):
        raise urllib.error.URLError("Name or service not known")

    monkeypatch.setattr(fixtures.urllib.request, "urlopen", offline)
    assert cli.main(["fetch-fixtures"]) == 1
    (line,) = capsys.readouterr().err.splitlines()
    assert "download failed" in line and "Check the network connection" in line


def test_cli_lets_unexpected_errors_raise(cli, b2_configured, monkeypatch):
    def bug(a):
        raise KeyError("bug")

    monkeypatch.setattr(cli, "cmd_releases", bug)
    with pytest.raises(KeyError):
        cli.main(["releases"])
