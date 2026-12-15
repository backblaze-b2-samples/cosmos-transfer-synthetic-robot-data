<!-- last_verified: 2026-12-15 -->
# Tech Debt Tracker

Known tech debt items. Agents update this when they discover or create tech debt.

## Open

| Description | Impact | Proposed Resolution | Priority |
|---|---|---|---|
| The job queue and write lock are in-process | A restart drops queued runs (they are marked failed on next read); two API processes on one `DATA_PREFIX` can race | Persist the queue (or use a job runner) and take a B2-side lock object per prefix before scaling past one process | Medium |
| `GET /runs` reads every `run.json` | Listing cost grows linearly with the number of runs | Keep a small run index object, or page the listing | Low |
| Release immutability is application-level | A key with `deleteFiles` can still remove release objects outside the app | Document and optionally script Object Lock retention for `releases/` | Low |
| Only the `robot_example` fixture clip is used | The demo varies one clip; other upstream robot assets were not adopted because their separate provenance was not confirmed (the multiview AgiBot folder carries its own README) | Confirm the license of further `assets/` clips before adding them to `fetch-fixtures` | Low |
| Frontend has no component/render tests; e2e drives the run, release and publish pages against a mocked API | Loading, error and empty states are not render-tested, and no e2e runs a full job through the stub generator | Add jsdom + @testing-library/react render tests and a stub-generator e2e | Medium |
| Download counter & `/metrics` not durable across restart/replicas | Counter resets on redeploy (ephemeral FS); both fragment across replicas | Back the counter with a shared store (Redis/DB); label/aggregate metrics per instance. Relocated to `repo/counter.py` and documented in RELIABILITY.md | Medium |
| Audio/Video metadata fields declared but never extracted | `duration_seconds`/`codec`/`bitrate` always null; real extraction needs a system dependency (ffmpeg/ffprobe or libmediainfo), not a pip-only lib | Add an audio/video extractor in `service/metadata.py`, or drop the fields from `FileMetadataDetail` | Low |
| `GET /files` has no pagination: `/files` shows only the newest 100 objects | An older object is unreachable from the UI. The browser now *states* the truncation (`lib/file-list-limit.ts`) instead of claiming "everything in your bucket", but there is still no way to page or search to an older key | Add cursor pagination to `GET /files` (pass through S3's `ContinuationToken` rather than slicing a full scan) plus "Load more"/search in `FileBrowser` | Medium |
| No auth layer or placeholder | Every consumer designs auth from scratch; unclear where it plugs in | Add example middleware (API-key or JWT) + docs for the seam | Low |
| No `docker-compose.yaml` | Manual venv + dual-process startup slows first run | Add compose with `web` + `api` services and Dockerfiles | Low |
| No dedicated connection-status banner | Offline only surfaced reactively per failed query | Add a global connectivity banner (route + global error boundaries already exist) | Low |
| The library opens on the Runs tab | Captures, the first input of the workflow, are not the default view | Open on Captures when there are no runs yet, else keep Runs | Low |
| An unnamed run shows its id as the page title and again beside the status badge | Redundant header on the run page | Show the id once when the run has no name | Low |
| Publishing to an existing dataset name silently creates its next version | A user can append to a dataset they meant to start fresh | State in the publish dialog that the name exists and which version will be created | Medium |
| The Release column of the library Runs tab is plain text | No direct link from a run row to its release | Link the release version to its release page | Low |
| No capture upload control in the UI | Captures are seeded only by the CLI (`pnpm data seed-capture`) | Add an upload form that records source and license, as the CLI does | Medium |
| The release page guardrail badge shows the bare status value | It lacks the "guardrail:" label the run page uses | Reuse the run page badge label | Low |
| Unknown run and release pages offer only a Retry button | No in-page link back to the library or the releases list (the sidebar still works) | Add a back link to the not-found state | Low |
| Publishing shows only a disabled "Publishing..." label | No spinner or stage while a slow bucket copies objects | Show a spinner and the copy progress | Low |
| Library rows have no media previews | Clip previews appear only on run and release pages | Add a small thumbnail per run and release row | Low |
| At 390px the Runs table scrolls inside its card and hides the Release column | Phone users get no hint that more columns exist | Add a scroll hint or a stacked phone layout | Low |
| At 390px the Replay button extends past the clip card edge | Minor overflow on phones | Let the clip card actions wrap | Low |

## Resolved

| Description | Resolution |
|---|---|
| Byte-exact OpenAPI comparison against floating Python dependencies | Added `services/api/requirements.lock`, a complete Python 3.12 resolution installed by setup and CI. Intentional dependency refreshes now update the lock and `docs/api/openapi.json` together, so routine verification does not absorb upstream schema churn. |
| Rich metadata (checksums/EXIF/PDF) unavailable for already-stored files | `GET /files-by-key/detail` recomputes `FileMetadataDetail` on demand from the object bytes; `FileMetadataPanel` mounted in the Files preview dialog behind a lazy "Detailed metadata" disclosure |
| No CI: quality gates ran only when a human remembered | `.github/workflows/ci.yml` runs all three `pnpm verify` gates (`check:agent-docs`, `verify:api`, `verify:web`) as parallel jobs on PR and push to `main` |
| README called AGENTS.md a "~100 line" entry point and concurrent `pnpm verify` shared Next.js's build lock | Replaced the stale size claims with bounded wording; the workflow supports one verification per worktree, documents the narrow `.next/lock` recovery, pre-commit use, timing, and separate E2E prerequisites |
| SVG stored-XSS; declared MIME trusted; unused `python-magic` dep | Dropped SVG from allow-list; added magic-byte signature check; removed dead `python-magic` |
| No rate limiting → DoS + B2 cost amplification | Per-IP fixed-window limiter (`runtime/ratelimit.py`), read/write budgets |
| Counter persistence lived in the service layer (layering violation) | Moved file I/O to `repo/counter.py` behind `get/increment_download_count` |
| CORS `allow_credentials=True` with no auth + regex escape hatch | Default `allow_credentials=False`; empty origins filtered |
| No security headers on API responses | `X-Content-Type-Options: nosniff` + `Referrer-Policy: no-referrer` on every response |
| Key-addressed ops could target any bucket object | Opt-in `ALLOWED_KEY_PREFIX` confinement (off by default, preserves arbitrary-key routes) |
| Unguarded `int(content-length)`; public `/docs`; uncached `/health` B2 call | Content-Length parse guarded; `ENABLE_DOCS` toggle; connectivity cached ~5s |
| FastAPI `/docs` & `/redoc` undocumented | Documented in README; `ENABLE_DOCS` toggle added |
| `NEXT_PUBLIC_API_URL` missing from `.env.example` | Added with guidance |
| `get_upload_stats()` / `list_files()` object listing capped at 1000 | Shared `_list_all_objects()` paginator follows `ContinuationToken` |
| `datetime.utcnow()` deprecated in Python 3.12+ | Replaced with `datetime.now(UTC)` |
| S3 client recreated on every API call | Cached module-level singleton via `lru_cache` |
| Metrics counters not thread-safe | Guarded by `threading.Lock` |
| `_humanize_bytes` duplicated in Python | Extracted to `app/types/formatting.py` |
| `humanizeBytes` / `formatDate` duplicated in TypeScript | Extracted to `lib/utils.ts` (tested) |
| Custom `FileNotFoundError` shadowed the built-in | Renamed to `FileNotFoundServiceError` |
| No test harness for feature specs | pytest suite across upload, files, activity, errors, validation, rate limit, pagination |
