<!-- last_verified: 2026-12-15 -->
# Architecture

## Components

<!-- gen:begin arch-components -->
Generate synthetic variations of real robot captures with NVIDIA Cosmos-Transfer2.5 on one GPU, with every guardrail enabled, and publish them to Backblaze B2 as immutable, checksummed dataset releases whose clips trace back to their source capture, control input and generation settings.

- **apps/web/**: Next.js 16, React 19, Tailwind v4, shadcn/ui, TanStack Query
  - Dataset Library (`/`): captures, runs and releases under the sample's own prefix
  - Guarded Generation (`/runs/new`): fixed-seed Cosmos-Transfer2.5-2B variations with all guardrails on
  - Lineage Manifest (`/run`): per-clip source, checksum, prompt, controls, model, revision, license, seed and synthetic label
  - Immutable Releases (`/release`): versioned release prefixes with a SHA-256 for every object
  - Bucket Explorer (`/files`): browse, preview and download every object in the bucket
  - Settings (`/settings`): theme and default dataset name
- **services/api/**: FastAPI, Python 3.12+, boto3, Pydantic v2, OpenCV, imageio-ffmpeg; NVIDIA Cosmos-Transfer2.5 and PyTorch in a pinned Python 3.10 venv on the GPU host
  - REST API for every operation the frontend consumes, exported to `docs/api/openapi.json`
  - Backblaze B2 (S3-compatible API) access isolated in the `repo/` layer
  - Capture Staging: stage robot captures from B2 and verify their SHA-256
  - Edge Controls: Canny edge control videos stored with each run
  - Replay: re-run one manifest entry with the same settings
  - Metadata Extraction: image dimensions, EXIF, PDF info, checksums in the explorer
  - Structured JSON logging with request tracing, plus `/health` and Prometheus `/metrics`
- **packages/shared/**: TypeScript types generated from the API contract by `pnpm gen:api`, consumed by `apps/web/` as a workspace dependency (pnpm workspaces)
<!-- gen:end arch-components -->

## Backend Layering

The API follows a strict layered architecture:

```
types/     Pydantic models: no logic, no imports from other layers
  |
config/    Settings (pydantic-settings): depends only on types
  |
repo/      Data access and external adapters (boto3, ffmpeg, OpenCV, the
           Cosmos subprocess): no business logic
  |
service/   Business logic: calls repo, returns types
  |
runtime/   FastAPI routes: calls service, never repo directly
```

### Layering Rules

1. Dependencies flow downward only: `types` -> `config` -> `repo` -> `service` -> `runtime`
2. No backward imports (e.g., service must not import from runtime)
3. `boto3` only allowed in `repo/` layer
4. All boundary data uses Pydantic models (no raw dicts across layers)
5. Authored Python files under `services/api/app/` stay under 300 lines

### Directory Structure

<!-- gen:begin arch-directory -->
```
services/api/
  main.py                  App entrypoint, middleware, router registration
  app/
    types/                 Pydantic models, and the response-model base
    config/                Settings loaded from environment
    repo/                  B2 S3 client (data access layer)
    service/               Business logic
    runtime/               FastAPI route handlers
  scripts/                 Operational scripts (OpenAPI export, bucket CORS)
  tests/                   pytest tests (structural + integration)
```
<!-- gen:end arch-directory -->

## Boundary Invariants

- **No external SDK leakage**: `boto3` is only imported in `app/repo/`. The pipeline reaches B2 through the `ObjectStore` protocol in `repo/object_store.py`, implemented over the one boto3 client in `repo/b2_client.py` (so every call carries the `b2ai-cosmos-synthetic-data-releases` user agent and the endpoint derived from `B2_REGION`). Unit tests swap in an in-memory store.
- **The model runs out of process**: `repo/generators.py` runs the pinned upstream CLI (`examples/inference.py`) as a subprocess in its own Python 3.10 venv. The API process never imports torch, so `services/api/requirements.txt` stays light and the whole app runs on a laptop with the stub generator.
- **Guardrails cannot be turned off from the app**: no setting, endpoint or CLI flag disables them. Preflight refuses a run when `COSMOS_SMOKE` is set; the child process always gets `--no-keep-going`, `HF_HUB_OFFLINE=1` and `UV_OFFLINE=1`; the guardrail gate in `service/guardrail.py` decides from the exit code and log lines before anything is labeled or stored.
- **No raw dicts at boundaries**: All data crossing layer boundaries uses typed Pydantic models; generator outcomes and pins are frozen dataclasses.
- **No cross-layer mutable state**: Configuration is read-only after init. Intra-layer state (listing cache, B2 connectivity cache, download counter, rate-limit and metrics state, the job queue in `service/jobs.py`) is module-local and lock-guarded. `service/errors.py` holds the one process write lock for run records, manifests and release version allocation.
- **Validated inputs**: All HTTP inputs validated by FastAPI/Pydantic. Robot, session and dataset names match `^[a-z0-9][a-z0-9-]{0,62}$`; run and clip ids match `<YYYYMMDDTHHMMSSZ>-<8 hex>`; source keys must be `.mp4` captures of the requested robot and session. File keys reject empty and path-traversal patterns.

## Generation Pipeline

One run is `stage -> controls -> generate -> gate -> label -> manifest`, executed by one in-process worker thread (one GPU job at a time; not a scheduler):

1. **Stage** (`repo/staging.py`): download each capture to `STAGING_DIR` and check its SHA-256 against the `sha256` object metadata recorded at seed time.
2. **Controls** (`repo/edge_control.py`): Canny edges at the upstream `medium` thresholds (100/200), same resolution, frame count and fps as the source; stored under `synthetic/<run>/controls/` and passed to the model as `edge.control_path`.
3. **Generate** (`repo/generators.py`): Cosmos-Transfer2.5-2B through the pinned CLI with all of the run's specs in one call, or the CPU stub. `GENERATOR=auto` picks Cosmos only with a CUDA GPU and `COSMOS_TRANSFER_DIR`.
4. **Gate** (`service/guardrail.py`): fail on a non-zero exit, a block line, a disabled-guardrail line, or a clip without both pass lines. The log is stored either way.
5. **Label** (`repo/mp4_labels.py`): remux with container tags (`synthetic=true`, `ai_generated=true`, ...), read them back, upload under `clips/`.
6. **Manifest** (`service/manifest.py`): one complete lineage entry per clip, written to `manifest.jsonl` and the run record.

Releases copy a complete run server-side to `releases/<dataset>/v<N>/` and write `_SUCCESS.json` last. Pins (code commit, model revisions, licenses, the preset) live in one module, `app/config/cosmos.py`.

### Key layout

```
robot-data/capture/<robot>/<session>/<clip>.mp4          metadata: sha256, source, license
robot-data/synthetic/<run>/run.json                      run record (status, inputs, entries)
robot-data/synthetic/<run>/controls/<stem>.edge.mp4      the control the model used
robot-data/synthetic/<run>/clips/<clip_id>.mp4           labeled synthetic clip
robot-data/synthetic/<run>/manifest.jsonl                one lineage entry per clip
robot-data/synthetic/<run>/logs/generation.log           kept for passed and failed runs
robot-data/releases/<dataset>/v<N>/{clips/,controls/,manifest.jsonl,_SUCCESS.json}
```

## Deployment

- **Local dev**: `pnpm dev` runs both services via `concurrently` (web `localhost:3000`, API `localhost:8000`). Without a CUDA GPU the API uses the stub generator, so the whole flow (stage, controls, label, manifest, publish, verify, replay) runs on any laptop.
- **GPU host**: real generation needs one NVIDIA GPU with driver >= 570.124.06 (reference run: one A100 80 GB). [infra/gpu-vm/README.md](infra/gpu-vm/README.md) covers the setup (`pnpm gpu:setup`), running the API with `GENERATOR=cosmos`, reaching the UI over an SSH tunnel, and destroying the host when done.
- **No hosted deployment target**: the serverless targets the starter kit supports cannot host a CUDA generator, so this sample ships none (`deployment_targets` is empty). The `infra/vercel/` and `infra/railway/` runbooks are starter-kit scaffolding kept for the doc generator; this sample has no Vercel or Railway config.

External provisioning and deployment remain explicit user-approved actions.

## Data Stores

<!-- gen:begin arch-data-stores -->
- **Backblaze B2 (S3-compatible API)**: the only data store; there is no application database
  - Every object this app writes lives under the `robot-data/` key prefix of one bucket
  - Listing, per-key metadata and presigned URLs all come from the S3 surface below
  - The primary entity is `RunRecord`; one run is one object
<!-- gen:end arch-data-stores -->

## External Services

<!-- gen:begin arch-external-services -->
- **Backblaze B2 (S3-compatible API)**: reached only through `services/api/app/repo/`, using:
  - `get_object`: stage source clips, read run records and manifests, and re-read release objects to verify checksums
  - `put_object`: store captures, control videos, labeled clips, manifests, logs and each release's _SUCCESS.json
  - `list_objects_v2`: list captures, runs and release versions, and back the full-bucket explorer
  - `head_object`: read a capture's recorded checksum before download, and the /health probe
  - `copy_object`: copy a run's clips and controls into a new release prefix server-side
  - `delete_object`: delete an unpublished run
  - `presigned GET`: inline playback of source, control and generated clips, and explorer downloads
<!-- gen:end arch-external-services -->

## Trust Boundaries

See [docs/SECURITY.md](docs/SECURITY.md) for full security documentation.

- **Frontend -> API**: CORS-restricted to configured origins. `CORSMiddleware` is registered LAST in `main.py` (outermost) so it wraps **every** response, including uncaught-exception 500s. See [docs/RELIABILITY.md](docs/RELIABILITY.md#error-handling). A per-IP rate-limit middleware sits inner to CORS; see [docs/SECURITY.md](docs/SECURITY.md#rate-limiting).
- **API -> B2**: authenticated via application keys, signature v4, S3-compatible API only.
- **Client -> B2**: presigned GET URLs only (10-min expiry): inline for video playback and previews, attachment for downloads. The bucket stays private and the browser never writes to it.
- **API -> Cosmos subprocess**: local process on the same host; inputs are files the API wrote (spec JSONs, staged clips, controls); the child gets the API environment minus `COSMOS_SMOKE`, plus `HF_HUB_OFFLINE=1` and `UV_OFFLINE=1`.
- **Hugging Face**: contacted only by `infra/gpu-vm/setup_cosmos.sh` (with `HF_TOKEN`) to fetch the pinned snapshots; never during generation.

## Data Flows

- **Seed**: CLI `seed-capture` / `fetch-fixtures` -> SHA-256 computed locally -> `put_object` with `sha256`, `source`, `license` metadata
- **Run**: Browser -> `POST /runs` (202) -> worker: `head_object` + `get_object` (stage) -> `put_object` controls -> subprocess -> `put_object` log -> gate -> `put_object` clips, manifest, run record; the browser polls `GET /runs/{id}`
- **Publish**: Browser -> `POST /releases` -> `list_objects_v2` (next version, empty prefix) -> `copy_object` clips and controls -> `put_object` manifest -> `put_object` `_SUCCESS.json` last
- **Verify**: Browser -> `POST /releases/{dataset}/v{N}/verify` -> `get_object` of every listed object -> SHA-256 comparison
- **Playback**: Browser -> `GET /files-by-key/preview?key=` -> presigned inline GET -> `<video>` streams from B2
- **Explorer delete**: Browser -> `DELETE /files-by-key?key=` -> 409 under `synthetic/` and `releases/`, else `delete_object`

## Observability

- Structured JSON logging on all requests with `request_id`; run failures are logged and recorded on the run
- Request timing middleware (duration per request; also the catch-all that converts uncaught exceptions to a typed JSON 500)
- `/metrics` endpoint (Prometheus format: request count and latency)
- `/health` endpoint (B2 connectivity check); `/model` reports the active generator, why it was chosen, and whether CUDA is visible
- Every run keeps its generation log in B2 at `synthetic/<run>/logs/generation.log`

## API Contract

<!-- gen:begin arch-api-contract -->
- Checked-in OpenAPI artifact: `docs/api/openapi.json`
- Export / check: `pnpm contract:export` / `pnpm contract:check`
- Generate the client seam from it: `pnpm gen:api` (drift gate: `pnpm gen:check`)
- FastAPI freshness test: `services/api/tests/test_openapi_contract.py`
- Frontend route drift test: `apps/web/src/lib/api-contract.test.ts`

The FastAPI routers and Pydantic models are the single source of truth. The
frontend's `API_CLIENT_ROUTES` registry, the `qk` query-key factory and the
shared TypeScript types are **generated** from the exported artifact by
`pnpm gen:api`, so the client cannot drift from the backend: there is no
hand-written copy left to disagree. The two contract tests are kept as a
belt-and-braces check that the generated files and the committed artifact are
still in step.

| Route | Returns | Generated client route |
| --- | --- | --- |
| `DELETE /files-by-key` | `DeleteFileResponse` | `fileByKeyDelete` |
| `DELETE /files/{key}` | `DeleteFileResponse` | `legacyFileDelete` |
| `DELETE /runs/{run_id}` | `DeleteRunResponse` | `deleteRun` |
| `GET /captures` | `CaptureClip[]` | `captures` |
| `GET /files` | `FileMetadata[]` | `files` |
| `GET /files-by-key/detail` | `FileMetadataDetail` | `fileByKeyDetail` |
| `GET /files-by-key/download` | `FileUrlResponse` | `fileByKeyDownload` |
| `GET /files-by-key/metadata` | `FileMetadata` | `fileByKeyMetadata` |
| `GET /files-by-key/preview` | `FileUrlResponse` | `fileByKeyPreview` |
| `GET /files/{key}` | `FileMetadata` | `legacyFileMetadata` |
| `GET /files/{key}/download` | `FileUrlResponse` | `legacyFileDownload` |
| `GET /files/{key}/preview` | `FileUrlResponse` | `legacyFilePreview` |
| `GET /files/stats` | `UploadStats` | `fileStats` |
| `GET /files/stats/activity` | `DailyUploadCount[]` | `uploadActivity` |
| `GET /health` | `HealthStatus` | `health` |
| `GET /metrics` | n/a | _server-only_ |
| `GET /model` | `ModelInfo` | `model` |
| `GET /releases` | `ReleaseSummary[]` | `releases` |
| `GET /releases/{dataset}/v{version}` | `ReleaseRecord` | `release` |
| `GET /runs` | `RunSummary[]` | `runs` |
| `GET /runs/{run_id}` | `RunRecord` | `run` |
| `POST /releases` | n/a | `publishRelease` |
| `POST /releases/{dataset}/v{version}/verify` | `ReleaseVerification` | `verifyRelease` |
| `POST /runs` | n/a | `createRun` |
| `POST /runs/{run_id}/entries/{clip_id}/replay` | n/a | `replayEntry` |
<!-- gen:end arch-api-contract -->

## Canonical Files

<!-- gen:begin arch-canonical-files -->
Hand-written: this is the file to edit:

- Layered API handler: `services/api/app/runtime/`
- Service orchestration: `services/api/app/service/`
- B2 data access (repo layer): `services/api/app/repo/b2_client.py`
- Pydantic models: `services/api/app/types/` (`base.py` carries the response-model config)
- Config (pydantic-settings): `services/api/app/config/settings.py`
- Structural tests: `services/api/tests/test_structure.py`
- OpenAPI exporter: `services/api/scripts/export_openapi.py`
- Frontend API client (error policy, transport, fallback): `apps/web/src/lib/api-client.ts`
- Frontend data layer (caching, invalidation, polling): `apps/web/src/lib/queries.ts`
- Shared type barrel: `packages/shared/src/types.ts`
- Generator policy: `scripts/gen/api-gen.config.json`
- Sample manifest behind the generated docs: `docs/exec-plans/sample.json`

Generated: **never hand-edit**; change the source and re-run the command:

- `docs/api/openapi.json`: `pnpm contract:export` (source: the routers and models)
- `packages/shared/src/generated/api-types.ts`: `pnpm gen:api`
- `apps/web/src/lib/generated/api-routes.ts`: `pnpm gen:api`
- `apps/web/src/lib/generated/query-keys.ts`: `pnpm gen:api`
- The marker-delimited regions of this file, `AGENTS.md`, `README.md`, the reference pages in `docs/`, and the `infra/` runbooks: `pnpm gen:docs`
<!-- gen:end arch-canonical-files -->

## Core Features

<!-- gen:begin arch-core-features -->
- [Dataset Library](docs/features/dataset-library.md): captures, runs and releases under the sample's own prefix
- [Capture Staging](docs/features/capture-staging.md): stage robot captures from B2 and verify their SHA-256
- [Edge Controls](docs/features/edge-controls.md): Canny edge control videos stored with each run
- [Guarded Generation](docs/features/generation.md): fixed-seed Cosmos-Transfer2.5-2B variations with all guardrails on
- [Lineage Manifest](docs/features/lineage-manifest.md): per-clip source, checksum, prompt, controls, model, revision, license, seed and synthetic label
- [Immutable Releases](docs/features/releases.md): versioned release prefixes with a SHA-256 for every object
- [Replay](docs/features/replay.md): re-run one manifest entry with the same settings
- [Bucket Explorer](docs/features/file-browser.md): browse, preview and download every object in the bucket
- [Metadata Extraction](docs/features/metadata-extraction.md): image dimensions, EXIF, PDF info, checksums in the explorer
- [Settings](docs/features/settings.md): theme and default dataset name
<!-- gen:end arch-core-features -->

## References

<!-- gen:begin arch-references -->
- [docs/SECURITY.md](docs/SECURITY.md): security principles and implementation
- [docs/RELIABILITY.md](docs/RELIABILITY.md): reliability expectations
- [AGENTS.md](AGENTS.md): architectural invariants and agent instructions
<!-- gen:end arch-references -->
