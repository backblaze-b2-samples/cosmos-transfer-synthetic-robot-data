<!-- last_verified: 2026-12-15 -->
# Feature: Dataset Library

## Purpose
One screen for everything under the sample's own prefix: the real captures, the runs generated from them, and the releases published from those runs.

## Used By
- UI: `/` (tabs Captures, Runs, Releases), "New run" button
- API: `GET /captures`, `GET /runs`, `GET /releases`

## Core Functions
- `apps/web/src/components/dataset/library-tables.tsx`: `CapturesTable`, `RunsTable`, `ReleasesTable`
- `apps/web/src/lib/queries.ts`: `useCaptures`, `useRuns`, `useReleases`

## Canonical Files
- Pattern exemplar: `apps/web/src/components/dataset/library-tables.tsx`

## Inputs
- Objects under `DATA_PREFIX` (default `robot-data/`)

## Outputs
- Read-only tables; links to `/run?id=` and `/release?dataset=&version=`

## Flow
- Captures: every `.mp4` under `capture/<robot>/<session>/`, with size, the recorded SHA-256 (or "missing") and license.
- Runs: newest first with status, generator, clip count and the release they were published as. The list re-polls while any run is active.
- Releases: one row per `v<N>` prefix; a version without `_SUCCESS.json` shows "Incomplete" and has no detail link.
- Each row needs one object read (`run.json` per run, `_SUCCESS.json` per release). The API reads them concurrently (`services/api/app/service/fanout.py::parallel_map`, 8 workers) and lists run ids with one delimited listing, keeping the newest-first and dataset/version order. Serial reads made a 13-run, 6-release library wait about 7 s and 3.5 s.

## Edge Cases
- No captures -> empty state points to `pnpm fixtures:fetch`
- A capture without `sha256` metadata -> "missing" badge; it cannot be selected for a run

## UX States (if applicable)
- Empty, Loading (skeleton rows under a `role="status"` line such as "Loading runs from B2..."), Error (`ErrorState` with retry) per tab

## Verification
- Test files: `apps/web/src/lib/run-status.test.ts`, `services/api/tests/test_pipeline_api.py`, `services/api/tests/test_library_listing.py`, `apps/web/e2e/run-and-release-pages.spec.ts`
- Focused verify command: `pnpm test:web`
- Default pre-PR verify command: `pnpm verify`
- Pass criteria: a seeded capture, a run and a release each appear in their tab

## Related Docs
- [docs/features/file-browser.md](file-browser.md)
- [docs/app-workflows.md](../app-workflows.md)
