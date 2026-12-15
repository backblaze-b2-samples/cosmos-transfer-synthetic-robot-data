<!-- last_verified: 2026-12-15 -->
# Feature: Immutable Releases

## Purpose
Turn a complete run into a versioned dataset that cannot change after a team trains on it, with a SHA-256 for every object so anyone can check that.

## Used By
- UI: Publish dialog on `/run`, Releases tab on `/`, `/release?dataset=&version=` (detail with an inline player per released clip, and Verify)
- API: `POST /releases` (201), `GET /releases`, `GET /releases/{dataset}/v{version}`, `POST /releases/{dataset}/v{version}/verify`
- CLI: `pnpm data publish`, `pnpm data releases`, `pnpm data verify`

## Core Functions
- `app/service/releases.py`: `publish`, `list_releases`, `get_release`, `verify_release`
- `app/repo/release_store.py`: `next_version`, `versions`, `prefix_has_objects`, `read_success`, `write_success`

## Canonical Files
- Pattern exemplar: `services/api/app/service/releases.py`

## Inputs
- `PublishReleaseRequest`: `dataset` (slug), `run_id`

## Outputs
- `robot-data/releases/<dataset>/v<N>/clips/`, `controls/`, `manifest.jsonl`, `_SUCCESS.json`
- `_SUCCESS.json`: `{dataset, version, run_id, created_at, generator, model, model_revision, attribution, object_count, objects: [{key, sha256, size_bytes}]}` covering every object in the release except itself. `attribution` is `"Built on NVIDIA Cosmos"` for Cosmos-generated releases (the NVIDIA Open Model License notice that anyone training on the data inherits) and absent for stub releases
- The run record gains `released_as: "<dataset>/v<N>"`

## Flow
- Under the process write lock: load the run; refuse unless it is `complete`, not yet published, every entry passed its generator's guardrail gate, and every entry is complete.
- `N` is one above the highest `v<N>` found by listing `releases/<dataset>/`.
- Refuse if any object already exists under the target prefix.
- `copy_object` each clip and each control server-side (metadata kept), write the release manifest with keys rewritten to the release (original run keys kept as `run_output_key` and `controls[].run_key`).
- Write `_SUCCESS.json` LAST. A prefix without it is listed as `complete: false` ("Incomplete") and its detail returns 404.
- Verify re-reads every object listed in `_SUCCESS.json` from B2, compares SHA-256, and reports `mismatches`, `missing` and `unexpected` objects.
- No endpoint or command edits or deletes a release; the bucket explorer refuses deletes under `releases/` with 409.

## Edge Cases
- Run `failed`, still running, or already published -> 409
- Entry missing lineage or labels -> 409 naming the fields
- Target prefix not empty (a concurrent writer) -> 409, nothing written
- Process dies mid-publish -> objects without `_SUCCESS.json`; listed as Incomplete, never as published; the next publish takes `N+1`
- Stub run -> publishes, with `generator: stub` in the manifest and `_SUCCESS.json`

## UX States (if applicable)
- Empty: Releases tab explains how to publish
- Loading: skeleton with a "Loading releases from B2..." status line
- Publish dialog: starts from the Settings default name, else `<robot>-<session>-synthetic` (`apps/web/src/lib/dataset-name.ts`); an invalid name shows why under the field (linked with `aria-describedby`) and that Publish stays disabled until it is valid
- Error: `ErrorState`; Verify shows a destructive alert listing each mismatched, missing or unexpected key

## Verification
- Test files: `services/api/tests/test_pipeline_releases.py`, `test_pipeline_api.py`, `live_tests/test_pipeline_stub_e2e.py` (steps 4 and 5)
- Required cases: v1 then v2, `_SUCCESS.json` written last and covering every object, Cosmos releases carrying the attribution and stub releases without it, existing prefix refused, tampered object, extra object alone and deleted object alone each fail verify, entry with `synthetic` false or a wrong `synthetic_label` refused (service and 409 route), incomplete release listed as such, failed run refused
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_pipeline_releases.py`
- Default pre-PR verify command: `pnpm verify`
- Full local verify command: `pnpm test:live`
- Pass criteria: verify returns `ok: true` for every untouched release

## Related Docs
- [docs/RELIABILITY.md](../RELIABILITY.md)
- [docs/SECURITY.md](../SECURITY.md)
