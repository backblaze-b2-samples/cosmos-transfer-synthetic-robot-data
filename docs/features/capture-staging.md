<!-- last_verified: 2026-12-15 -->
# Feature: Capture Staging

## Purpose
Copy the real robot clips a run reads from B2 to local disk, and prove each one is byte-identical to what was recorded when it was seeded.

## Used By
- UI: Captures tab of the Dataset library (`/`), source picker on `/runs/new`
- API: `GET /captures`; staging runs inside every run (`POST /runs`)
- CLI: `pnpm data seed-capture`, `pnpm fixtures:fetch`

## Core Functions
- `app/service/captures.py`: `list_captures`, `seed_capture`, `fetch_fixtures`
- `app/repo/staging.py`: `stage_clip`, `verify_local`, `file_sha256`
- `app/repo/fixtures.py`: `download_verified`

## Canonical Files
- Pattern exemplar: `services/api/app/repo/staging.py`

## Inputs
- Capture key `robot-data/capture/<robot>/<session>/<clip>.mp4` (B2)
- Object metadata written at seed time: `sha256`, `source`, `license`

## Outputs
- Local file under `STAGING_DIR/<run_id>/sources/`, removed when the run ends
- The run record's `sources[]` gains each clip's verified SHA-256 and license

## Flow
- Captures enter B2 only through the CLI: `seed-capture` hashes the local file and uploads it with `sha256`, `source` and `license` metadata. There is no browser upload.
- `fetch-fixtures` downloads the pinned fixture clip (and its prompt file) from the Cosmos-Transfer2.5 repository at the pinned commit, checks a SHA-256 pinned in `app/config/cosmos.py`, then seeds it.
- At run time, `stage_clip` reads the expected SHA-256 with `head_object`, downloads to a `.part` file, hashes it, and renames it into place only on a match.

## Edge Cases
- Object has no `sha256` metadata -> staging fails, the run fails with "no recorded sha256 metadata"; the New run form disables that clip
- Downloaded bytes differ from the recorded hash -> `.part` file deleted, run fails with "checksum mismatch"
- Capture key outside the run's robot and session, or not `.mp4` -> `POST /runs` returns 400
- `robot` or `session` that is not a slug -> 400 (pattern `^[a-z0-9][a-z0-9-]{0,62}$`)
- CLI with a missing or placeholder `B2_*` variable -> refuses before any call, naming the variables and `docs/setup-b2.md`
- CLI hitting a refused B2 call, a staging error or a network error (for example `fetch-fixtures` offline) -> one `error:` line with the next step, exit code 1, no traceback (`tests/test_cli_refusal.py`)

## UX States (if applicable)
- Empty: Captures tab explains `pnpm fixtures:fetch` and `pnpm data seed-capture`
- Loading: skeleton rows
- Error: `ErrorState` with retry

## Verification
- Test files: `services/api/tests/test_staging.py`, `services/api/live_tests/test_pipeline_stub_e2e.py` (step 1)
- Required cases: verified stage, corrupted copy fails and is removed, missing metadata fails, missing object fails
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_staging.py`
- Default pre-PR verify command: `pnpm verify`
- Full local verify command: `pnpm test:live` with a test bucket in `.env`
- Pass criteria: every staged file's SHA-256 equals its capture's `sha256` metadata

## Related Docs
- [README.md](../../README.md)
- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [docs/app-workflows.md](../app-workflows.md)
