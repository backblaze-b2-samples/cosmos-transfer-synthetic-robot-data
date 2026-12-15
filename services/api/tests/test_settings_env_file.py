"""Settings read the repo-root env file whatever the working directory is.

`pnpm test:live*` runs pytest from services/api and never imports main.py (whose
load_dotenv fills os.environ), so a cwd-relative env file left every B2 setting
empty there and the live tests reported "degraded" or skipped.
"""

from pathlib import Path

from app.config import Settings
from main import REPO_ROOT_ENV


def _env_files() -> list[Path]:
    configured = Settings.model_config["env_file"]
    files = configured if isinstance(configured, (list, tuple)) else [configured]
    return [Path(f) for f in files]


def test_settings_read_the_repo_root_env_file_from_any_cwd(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    resolved = [f.resolve() for f in _env_files()]
    assert REPO_ROOT_ENV.resolve() in resolved
    assert REPO_ROOT_ENV.parent == Path(__file__).resolve().parents[3]
