<!-- last_verified: 2026-12-15 -->
# Feature: Replay

## Purpose
Re-run one manifest entry with exactly the same inputs and settings, and say how close the new clip is to the original.

## Used By
- UI: "Replay" button on each entry of `/run` (shown when the entry's generator is the active one)
- API: `POST /runs/{run_id}/entries/{clip_id}/replay` (202, returns the new run)
- CLI: `pnpm data replay --run-id <run> --clip-id <clip>`

## Core Functions
- `app/service/runs.py`: `replay_entry`
- `app/service/replay.py`: `original_entry`, `check_replayable`, `compare_with_original`
- `app/repo/video.py`: `video_stream_sha256`, `mean_abs_pixel_diff`

## Inputs
- An existing entry: its source key, control key and SHA-256, prompt, negative prompt, seed; the preset is the pinned one

## Outputs
- A new one-clip run with `replay_of: "<run_id>/<clip_id>"` (also on its entry)
- `replay_comparison`: `original`, `output_sha256_matches`, `mean_abs_pixel_diff`

## Flow
- Refuse with 409 when the entry's generator, model revision or code commit differs from the pinned ones of the active generator.
- Create a run with the entry's source and a single variation (same prompt, negative prompt, seed).
- In the controls stage, download the original control and verify its SHA-256 instead of recomputing it.
- After generation, compare with the original clip: `output_sha256_matches` hashes the video packets only (`ffmpeg -f hash`), because container tags differ (new run and clip ids); `mean_abs_pixel_diff` is averaged over all decoded pixels (0 to 255).

## Edge Cases
- Diffusion output is not guaranteed bit-identical across runs (GPU kernels, driver and library versions), so a Cosmos replay may report `false` with a small pixel difference; the stub replays bit-identically.
- Frame count or size differs -> `mean_abs_pixel_diff` is infinite
- Original run deleted -> 404

## Verification
- Test files: `services/api/tests/test_pipeline_releases.py`, `live_tests/test_pipeline_stub_e2e.py` (step 6)
- Required cases: settings copied, `replay_of` set, stub stream identical with zero difference, refused (service and 409 route) for another model revision or code commit; tests in `test_pipeline_gates.py`
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_pipeline_releases.py -k replay`
- Default pre-PR verify command: `pnpm verify`
- Pass criteria: a stub replay reports `output_sha256_matches: true`

## Related Docs
- [docs/features/lineage-manifest.md](lineage-manifest.md)
- [docs/RELIABILITY.md](../RELIABILITY.md)
