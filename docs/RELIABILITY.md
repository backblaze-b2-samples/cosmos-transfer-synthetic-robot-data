<!-- last_verified: 2026-12-15 -->
# Reliability

Reliability expectations and practices for this project.

## Single Writer

One API process owns a bucket's `DATA_PREFIX`. Run record updates, manifest writes and release version allocation run under one process lock (`WRITE_LOCK` in `app/service/errors.py`). Two API processes writing the same prefix can race on version numbers; the publish step's empty-prefix check refuses the loser with 409 rather than overwriting, but nothing coordinates them beyond that. Use a separate `DATA_PREFIX` (or bucket) per process.

## Job Queue

- One in-process worker thread runs one run at a time (`app/service/jobs.py`): one GPU job at a time, FIFO. It is not a scheduler and has no persistence.
- If the API stops mid-run, the queue is lost. The next time that run is read, `service/runs.py` marks it `failed` with "interrupted: the API process stopped before this run finished". Start a new run (the "Use these settings" button pre-fills it).
- Each Cosmos subprocess is killed after `COSMOS_TIMEOUT_SECONDS` (default 4 hours); the gate then fails the run.
- Local working files live under `STAGING_DIR/<run_id>/` and are removed when the run ends, pass or fail.

## Release Completeness

- Publishing writes every object first and `_SUCCESS.json` last. A release prefix without `_SUCCESS.json` is reported `complete: false` ("Incomplete" in the UI), returns 404 for detail and verify, and is never listed as published.
- A crash mid-publish leaves an incomplete prefix; the next publish to that dataset takes the next version number. Remove the incomplete prefix in the bucket if you want the number back.
- `POST /releases/{dataset}/v{N}/verify` re-reads every object and compares its SHA-256 with `_SUCCESS.json`, reporting mismatched, missing and unexpected keys.

## Replay Determinism

- The stub generator is deterministic: a replay reproduces the video stream byte for byte (`output_sha256_matches: true`, pixel difference 0).
- Diffusion output is not guaranteed bit-identical across runs, drivers or library versions, even with the same seed, model revision and code commit. A Cosmos replay reports `output_sha256_matches` (video packets only, container tags excluded) and `mean_abs_pixel_diff` (0 to 255) instead of asserting equality.
- Replay refuses entries generated with a different model revision or code commit than the pinned ones, so a comparison is never made across versions.

## Health Checks

- `GET /health` verifies B2 connectivity and returns `healthy` or `degraded` (HTTP 200 either way: read `b2_connected`).
- `GET /model` reports the active generator, the reason it was chosen, and whether CUDA is visible.
- The B2 client bounds connection attempts to 5 seconds, socket reads to 30 seconds, and standard retries to 3 total attempts.

## Error Handling

- Service errors map to HTTP statuses in one place (`app/runtime/http_errors.py`): not found 404, conflicts 409, invalid input 400, storage failures 502.
- Uncaught exceptions are converted to a typed JSON 500 (`{"detail": "Internal server error"}`, modeled by `app.types.ErrorResponse`) by the catch-all in `timing_middleware`.
- **Error responses carry CORS headers.** `CORSMiddleware` is registered LAST in `main.py` so it is the outermost middleware and wraps every response, including uncaught-exception 500s. Regression-guarded by `tests/test_error_handling.py::test_unhandled_exception_500_carries_cors_headers`.
- A run failure is never swallowed: the reason is stored on the run and the generation log is kept in B2.

## Logging

- Structured JSON logging via Python stdlib; every request gets a `request_id`
- Run failures log at WARNING with the run id

## Stateful Counters: durability caveats

The explorer's download counter and the `/metrics` counters are **in-process, per replica**. The download counter persists to `DOWNLOAD_COUNT_FILE` (default `.data/download_count.json` at the repo root); `/metrics` resets on restart.

## Rate Limiting

- Per-IP fixed-window limiter; `RATE_LIMIT_PER_MINUTE` / `RATE_LIMIT_WRITE_PER_MINUTE`. Rejected requests get `429` with `Retry-After`.

## Graceful Degradation

- No GPU: the stub generator keeps the whole pipeline usable; `/model` and the New run form say so.
- The full-bucket listing behind the explorer is cached, warmed at startup and served stale-while-revalidate (`LIST_CACHE_TTL_SECONDS`, default 300). Pipeline writes invalidate it. `WARM_LIST_CACHE_ON_STARTUP=false` skips the startup scan.
- The run page polls every 2 seconds while a run is active and stops when it ends.

## Deployment

- Local dev and the GPU host run the API as one long-lived process (required by the in-process queue and lock). See [infra/gpu-vm/README.md](../infra/gpu-vm/README.md).
- Configuration comes from the repo-root environment file or real environment variables; no environment values are committed.
