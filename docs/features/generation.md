<!-- last_verified: 2026-12-15 -->
# Feature: Guarded Generation

## Purpose
Generate fixed-seed synthetic variations of real captures with NVIDIA Cosmos-Transfer2.5-2B, with every guardrail on, and fail the run before anything is published if a guardrail blocks or cannot be proven to have run.

## Used By
- UI: `/runs/new` (create), `/run?id=` (progress and results)
- API: `POST /runs` (202), `GET /runs`, `GET /runs/{run_id}`, `DELETE /runs/{run_id}`, `GET /model`
- CLI: `pnpm data run`
- Job: one in-process worker thread (`app/service/jobs.py`), one GPU job at a time

## Core Functions
- `app/service/pipeline.py`: `execute` (stage, controls, generate, gate, label, manifest)
- `app/service/runs.py`: `create_run`, `get_run`, `list_runs`, `delete_run`
- `app/repo/generators.py`: `CosmosGenerator`, `StubGenerator`, `build_spec`, `build_command`, `select_generator`
- `app/repo/cosmos_preflight.py`: `run_preflight`, `child_env`, `detect_cuda`
- `app/service/guardrail.py`: `evaluate`

## Canonical Files
- Pattern exemplar: `services/api/app/repo/generators.py`
- Pins: `services/api/app/config/cosmos.py`

## Inputs
- `CreateRunRequest`: name?, robot, session, `source_keys` (1 to 8), `variations` (1 to 4: prompt, negative_prompt?, seed)
- The fixed preset: guidance 3, 35 steps, resolution "720" with `keep_input_resolution`, 93 frames per chunk, 1 conditional frame, edge weight 1.0, threshold `medium`, the upstream default negative prompt

## Outputs
- `RunRecord` at `robot-data/synthetic/<run>/run.json`, updated at each status and as each clip starts: `stage_started_at` (set on every status change), `clips_total` (sources times variations) and `clips_started` (clip i of N, from the stub loop or each Cosmos "Processing sample" line)
- `logs/generation.log` (always, pass or fail)
- After the gate passes: labeled clips under `clips/`, `manifest.jsonl`

## Flow
- `GENERATOR=auto` picks Cosmos when `nvidia-smi` reports a CUDA GPU and `COSMOS_TRANSFER_DIR` is set, else the stub. Cosmos-Transfer2.5 is CUDA-only upstream (flash-attn, driver >= 570.124.06): there is no MPS or CPU path.
- Preflight, before any GPU work: `COSMOS_SMOKE` must be unset (it disables guardrails upstream; the run is refused, never silently fixed); `git rev-parse HEAD` in `COSMOS_TRANSFER_DIR` must equal `45c6f0fb4c21d4bed8907a1e153326ad4b6686c0`; every pinned Hugging Face snapshot must be in `HF_HOME`, and the repos upstream loads without a revision must have `refs/main` at the pinned commit; CUDA must be visible.
- One spec JSON per clip (sources times variations). The pinned `examples/inference.py` accepts several `-i` files and loads the model once for all of them ("batch" mode, `Args.input_files` in v1.5.4), so a run makes one subprocess call: `<COSMOS_PYTHON> examples/inference.py -i <specs...> -o <out> --no-keep-going`, cwd `COSMOS_TRANSFER_DIR`.
- The child process gets the API's environment minus `COSMOS_SMOKE`, plus `HF_HUB_OFFLINE=1`, `UV_OFFLINE=1` (the pinned code runs `uvx 'hf>=1.3.5' download` at model load) and `HF_HOME`. The API process never imports torch.
- Per-clip `generation_seconds` is measured from each "Processing sample <clip_id>" log line to the next one (model loading happens before the first, so it is not counted).
- Guardrail gate (`service/guardrail.py`): the run fails, and nothing is written under `clips/` or to the manifest, when the exit code is non-zero, the log has a "Guardrail blocked" line or a "Guardrail checks on ... are disabled" line, or any clip's section lacks "Passed guardrail on prompt" or "Passed guardrail on generated video". The error names, per clip, the stage that blocked it (prompt, negative prompt or video) or the missing pass line, with the clip's seed and a short prompt.
- The stub generator (CPU, seconds per clip) applies a seed-driven color matrix to the source frames. Its entries say `guardrail: not-applicable-stub` and `generator: stub`.

## Edge Cases
- API restarts mid-run -> the in-memory queue is lost; the next read of that run marks it `failed` ("interrupted")
- `COSMOS_SMOKE` set, wrong commit, missing snapshot, no GPU -> run fails at `generating` with every preflight problem listed
- Subprocess runs past `COSMOS_TIMEOUT_SECONDS` (default 4 h) -> killed, non-zero exit, gate fails
- Delete while queued or running, or after publish -> 409

## UX States (if applicable)
- Empty: no captures -> the form says to choose a robot and session; the library explains how to seed
- Loading: status badge with spinner plus a live `role="status"` line with the stage, clip i of N and elapsed times (`RunProgress`, `lib/run-status.ts::runProgressText`); `/run` polls every 2 s until `complete` or `failed`
- `GET /model` reports the active generator's `code_repo` and `code_commit` (`stub-v1` for the stub), and the preset card heading says guardrails do not apply to the stub
- Error: failed runs show the recorded reason; the generation log stays linked

## Verification
- Test files: `services/api/tests/test_cosmos_generator.py`, `test_manifest_and_gate.py`, `test_pipeline_releases.py`, `test_pipeline_api.py`, `test_run_progress.py`; `apps/web/src/lib/run-progress.test.ts`, `new-run-schema.test.ts`, `preset-heading.test.ts`, `apps/web/e2e/run-and-release-pages.spec.ts`; `live_tests/test_cosmos_gpu.py` (GPU)
- Required cases: `--no-keep-going` and all specs in one call; `HF_HUB_OFFLINE=1`, `UV_OFFLINE=1` and no `COSMOS_SMOKE` in the child; each preflight refusal names its next step; commit mismatch; missing snapshot or drifted `refs/main`; each gate failure; a blocked run writes no clip and no manifest
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_cosmos_generator.py tests/test_manifest_and_gate.py`
- Default pre-PR verify command: `pnpm verify`
- Full local verify command: `pnpm test:live:gpu` on a CUDA host prepared with `pnpm gpu:setup`
- Pass criteria: on the GPU host the fixture run completes with `guardrail: passed` and a complete manifest entry

## Related Docs
- [infra/gpu-vm/README.md](../../infra/gpu-vm/README.md)
- [docs/features/lineage-manifest.md](lineage-manifest.md)
- [docs/SECURITY.md](../SECURITY.md)
