"""The CLI refuses to start while COSMOS_SMOKE is set, matching the API."""

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "cosmos_data.py"


@pytest.fixture
def cli():
    spec = importlib.util.spec_from_file_location("cosmos_data_cli", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop(spec.name, None)


def test_cli_refuses_to_run_when_cosmos_smoke_is_set(cli, monkeypatch, capsys):
    monkeypatch.setenv("COSMOS_SMOKE", "1")
    called = []
    monkeypatch.setattr(cli, "cmd_releases", lambda a: called.append(a) or [])
    assert cli.main(["releases"]) == 1
    assert called == []
    assert "COSMOS_SMOKE is set" in capsys.readouterr().err


def test_cli_runs_when_cosmos_smoke_is_unset(cli, monkeypatch):
    monkeypatch.delenv("COSMOS_SMOKE", raising=False)
    monkeypatch.setattr(cli, "cmd_releases", lambda a: [])
    assert cli.main(["releases"]) == 0
