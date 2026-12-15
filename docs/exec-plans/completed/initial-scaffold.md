# Initial scaffold plan: cosmos-transfer-synthetic-robot-data

Starter kit: `backblaze-b2-samples/vibe-coding-starter-kit` at commit `a36c06ae3d8d0dd2b070f20efa85f92d11f2cdb1`.
Published repository: `backblaze-b2-samples/cosmos-transfer-synthetic-robot-data`.

## 1. Purpose

**Problem:** Synthetic variations of real robot footage are only useful for training if every generated clip can be traced back to its source capture, control input, prompt, seed and exact model, and if a published dataset cannot change after a team trains on it.
**For:** Robotics and ML engineers who expand a small set of real robot captures into training data with an open video model on one GPU.
**What it does:**
- Stages selected robot capture clips from B2 to local disk and verifies their SHA-256 checksums
- Derives Canny edge control videos and stores them next to each generation run
- Generates fixed-seed variations with Cosmos-Transfer2.5-2B with every guardrail enabled
- Labels each clip as synthetic in its MP4 metadata and in a per-run lineage manifest
- Publishes immutable, versioned dataset releases with a SHA-256 for every object

**Where B2 fits:** B2 keeps the source captures, the control inputs, the generated clips and every dataset release in one bucket, so any training clip can be traced back to its inputs and settings.

Out of scope: Isaac Sim, training, fine-tuning, multi-GPU or batch scheduling, any control type other than Canny edge, any model other than the pinned Cosmos-Transfer2.5-2B checkpoint, guardrail bypass of any kind (including the upstream smoke mode), user accounts, and editing or deleting a published release.

### Pre-build trial (Cosmos-Transfer2.5-2B, Canny edge, all guardrails on, one A100 80 GB)

The trial ran the pinned release below on one NVIDIA A100 80 GB PCIe host (12 vCPU, 120 GB RAM, Ubuntu 22.04, driver 580.95.05), reading the clip and prompt from local files staged from B2 by presigned GET with SHA-256 verification.

| Item | Result |
|---|---|
| Code | `nvidia-cosmos/cosmos-transfer2.5` tag `v1.5.4`, commit `45c6f0fb4c21d4bed8907a1e153326ad4b6686c0` |
| Runtime | Python 3.10.22, torch 2.7.0+cu128, CUDA 12.8 |
| Guardrails | prompt, negative prompt and generated video passed; run used `--no-keep-going`; no blocked or disabled lines |
| Peak GPU memory | 59,969 MiB of 81,920 MiB (nvidia-smi, 500 ms sampling) |
| Output | 640x480, 30 fps, 121 frames, 4.03 s (input resolution kept) |
| Generation time | 35 denoising steps at about 14.7 s/step (about 8.6 min); 1,336 s wall time including first-run checkpoint download and model load |
| Input | `assets/robot_example/robot_input.mp4` from the pinned code repository (Apache-2.0) |

Trial spec (the sample's pinned generation preset): `guidance: 3`, `seed: 2025`, `num_steps: 35`, `resolution: "720"`, `keep_input_resolution: true`, `num_video_frames_per_chunk: 93`, `num_conditional_frames: 1`, `edge: {control_weight: 1.0, preset_edge_threshold: "medium"}`, and the upstream default negative prompt.

Build notes carried from the trial:
- The Cosmos runtime needs Python 3.10: the upstream `.python-version` selects 3.13, but the `flash-attn` wheel in the cu128 index is cp310 only. Install with `uv sync --python 3.10 --extra=cu128`. Upstream requires NVIDIA driver >= 570.124.06.
- `COSMOS_SMOKE=1` disables guardrails upstream, and `keep_going` defaults to on (a guardrail block is logged and skipped). The sample never sets the first, refuses to start when it is set, and always passes `--no-keep-going`.
- v1.5.4 loads `Qwen/Qwen3Guard-Gen-0.6B` and `google/siglip-so400m-patch14-384` without a revision. The setup script pre-fetches them at fixed SHAs, points the cache's `refs/main` at those SHAs, and every generation runs with `HF_HUB_OFFLINE=1`, so nothing unpinned can be fetched.
- The trial cache also held `google/siglip2-so400m-patch16-naflex` at `cc24074f717b612951c2dead130904ab9b65a81e`, downloaded during the run. The pinned source loads it in `SigLip2EmbImgContext` without a revision, so it is pre-fetched and pinned like the two above.

### Pinned components (`app/config/cosmos.py`, one typed constant)

| Component | Source | Revision (40-hex) | License | Role |
|---|---|---|---|---|
| Cosmos-Transfer2.5 code | `github.com/nvidia-cosmos/cosmos-transfer2.5` | `45c6f0fb4c21d4bed8907a1e153326ad4b6686c0` (tag `v1.5.4`) | Apache-2.0 | inference CLI `examples/inference.py` |
| Cosmos-Transfer2.5-2B | `nvidia/Cosmos-Transfer2.5-2B` (edge checkpoint `general/edge/...ema_bf16.pt`, as named in the pinned code) | `b67b64abda3801a9aceddbff2bdb86126c06db74` | NVIDIA Open Model License | generator |
| Cosmos-Predict2.5-2B | `nvidia/Cosmos-Predict2.5-2B` (`tokenizer.pth`) | `f176dc95b4a70f53ce01c4b302851595e7322b00` | NVIDIA Open Model License | video tokenizer |
| Cosmos-Reason1-7B | `nvidia/Cosmos-Reason1-7B` | `3210bec0495fdc7a8d3dbb8d58da5711eab4b423` | NVIDIA Open Model License | text encoder |
| Cosmos-Guardrail1 | `nvidia/Cosmos-Guardrail1` | `d6d4bfa899a71454a700907664f3e88f503950cf` | NVIDIA Open Model License | blocklist, video safety filter, face blur |
| Qwen3Guard-Gen-0.6B | `Qwen/Qwen3Guard-Gen-0.6B` | `fada3b2f655b89601929198343c94cd2f64d93cc` | Apache-2.0 | prompt guardrail |
| SigLIP so400m | `google/siglip-so400m-patch14-384` | `9fdffc58afc957d1a03a25b10dba0329ab15c2a3` | Apache-2.0 | video guardrail embeddings |
| SigLIP2 so400m naflex | `google/siglip2-so400m-patch16-naflex` | `cc24074f717b612951c2dead130904ab9b65a81e` | Apache-2.0 | see build note above |

Each checkpoint path comes from the pinned source and each license from the model card at its pinned revision. The NVIDIA models are gated on Hugging Face: `HF_TOKEN` is required for the one-time download, from an account that accepted their terms. Weights come only from `huggingface.co`. The one upstream asset in this repo is the Apache-2.0 fixture clip (section 4, Fixtures).

## 2. Architecture delta from vibe-coding-starter-kit

| keep (as-is) | trim (remove) | add (new) |
|---|---|---|
| Layered FastAPI (`types/ config/ repo/ service/ runtime/`), structured logging, `/health`, `/metrics`, rate limit, CORS-last ordering | Upload feature: `runtime/upload.py`, `service/upload.py`, `repo/b2_upload.py`, `types/upload.py`, upload tests, `/upload` page, `components/upload/*`, `upload-queue-context.tsx`, `upload-status.ts`, `upload-file-types.ts` and their tests, `e2e/upload.spec.ts` (captures enter B2 through the fixture/seed CLI, which records their checksum; synthetic data enters only through the pipeline) | `app/config/cosmos.py`: pinned components (section 1) and the trial generation preset |
| **Bucket explorer** (`/files`, `file-browser.tsx`, preview, metadata panel, file routes) | Dashboard: `components/dashboard/*` and `docs/features/dashboard.md`; `/` becomes the Dataset library | `app/repo/staging.py`: download capture clips to `STAGING_DIR`, verify SHA-256 against the object's `sha256` metadata, fail on missing or mismatched checksum |
| Metadata extraction for the explorer's metadata panel | Deploy configs that cannot host a CUDA generator: root `vercel.json`, `services/api/vercel.json`, `services/api/index.py`, `test_vercel_entrypoint.py`, `railway.json`, `services/api/railway.json`, `infra/vercel/`, `infra/railway/` | `app/repo/edge_control.py`: Canny edge control video with OpenCV at the thresholds of the upstream `medium` preset (read from the pinned source and cited in a comment), same frame count and resolution as the source, encoded with `imageio-ffmpeg` |
| Settings page + `settings-form.tsx` exemplar (fields rewritten, see below) | | `app/repo/generators.py`: `Generator` protocol; `StubGenerator` (deterministic, CPU, derives frames from the source with a seed-driven color transform, no model); `CosmosGenerator` (see below) |
| `/design` page, theme, command palette, sidebar, health banner | | `app/repo/mp4_labels.py`: remux with `-c copy -movflags +faststart+use_metadata_tags` and container tags `synthetic=true`, `ai_generated=true`, `synthetic_label=synthetic`, `generator`, `model`, `model_revision`, `seed`, `run_id`, `clip_id`, `comment`; `read_labels()` via `ffmpeg -i <file> -f ffmetadata -` |
| OpenAPI export, `pnpm gen:api`, `pnpm gen:docs`, doctor, setup, CI workflow | | `app/repo/run_store.py` (run record JSON, manifest JSONL, controls and clips under `synthetic/<run>/`), `app/repo/release_store.py` (next version, copy, `_SUCCESS.json`, verify) |
| `live_tests/test_b2_connectivity.py` | | `app/service/runs.py` (stage, controls, generate, label, manifest), `service/releases.py` (publish, list, verify), `service/replay.py`, `service/jobs.py` (in-process FIFO, one worker thread, one GPU job at a time; not a scheduler) |
| | | `app/runtime/captures.py`, `runtime/runs.py`, `runtime/releases.py`, `runtime/model.py` |
| | | `services/api/scripts/cosmos_data.py` CLI over the service layer: `seed-capture`, `fetch-fixtures`, `run`, `publish`, `releases`, `verify`, `replay`, so the GPU validation runs without the UI |
| | | `infra/gpu-vm/setup_cosmos.sh` and `infra/gpu-vm/README.md` (section 5) |
| | | `live_tests/test_pipeline_stub_e2e.py`, `live_tests/test_cosmos_gpu.py` (section 4) |
| | | Web: Dataset library `/` (sample asset explorer scoped to `DATA_PREFIX`), New run `/runs/new`, Run detail `/run?id=`, Release detail `/release?dataset=&version=` |

**CosmosGenerator** (`app/repo/generators.py`):
- Runs the pinned upstream CLI as a subprocess in its own Python 3.10 venv: `<COSMOS_PYTHON> examples/inference.py -i <spec.json ...> -o <out_dir> --no-keep-going`, cwd `COSMOS_TRANSFER_DIR`. The API process never imports torch. The pinned CLI accepts several spec files in one call, so a run passes all its specs at once and the model loads once (recorded in `docs/features/generation.md`).
- Spec per clip: the trial preset plus `video_path` (staged source), `prompt_path`/`prompt`, `negative_prompt`, `seed`, `name` (clip id), and `edge.control_path` set to the stored control video, so the control in B2 is exactly the one the model used.
- Preflight before every run, failing the run with a clear error: `COSMOS_SMOKE` is unset in the API environment (refuse if set, never unset it silently); `git rev-parse HEAD` in `COSMOS_TRANSFER_DIR` equals the pinned commit; each pinned Hugging Face repo has its pinned snapshot in `HF_HOME` and the unpinned ones have `refs/main` at the pinned SHA; CUDA is reported by `nvidia-smi`.
- Subprocess env: copied from the API env minus `COSMOS_SMOKE`, plus `HF_HUB_OFFLINE=1` and `HF_HOME`.
- Guardrail gate: the run fails, and nothing is written under `synthetic/<run>/clips/` or added to the manifest, if the exit code is non-zero, if the log contains a guardrail block or a "guardrail checks ... are disabled" line, or if any clip lacks both "Passed guardrail on prompt" and "Passed guardrail on generated video" lines. The log is stored as `synthetic/<run>/logs/generation.log` either way.

**Device rule.** Cosmos-Transfer2.5 is CUDA-only upstream (flash-attn, NVIDIA driver >= 570.124.06): no MPS or CPU path exists. `GENERATOR=auto` (default) picks `cosmos` when `nvidia-smi` reports a CUDA GPU and `COSMOS_TRANSFER_DIR` is set, else `stub`. Staging, edge extraction, labeling and publishing run on CPU anywhere, so the app and every test except the GPU-marked one never require a GPU.

Notes:
- **Bucket explorer tension.** Deleting an object under `synthetic/` or `releases/` from the explorer would break lineage or a release's immutability. The explorer stays; `DELETE /files/{key}` returns `409` for keys under `<DATA_PREFIX>synthetic/` and `<DATA_PREFIX>releases/`, pointing to the Dataset library. Browse, preview and download are unchanged.
- **Dependencies.** `requirements.txt` stays light: FastAPI, boto3, Pydantic, Pillow, pypdf (kept for the explorer), `imageio-ffmpeg`, `opencv-python-headless`, `numpy`. The Cosmos runtime (torch 2.7.0+cu128 and the rest) lives only in the upstream venv created by `setup_cosmos.sh`. `test_dependency_lock.py` keeps covering `requirements.txt`.
- **Deployment.** `deployment_targets` is empty: real generation needs a CUDA host. Local dev runs both services with `pnpm dev` and the stub generator.
- **Single writer.** One API process owns a bucket's `DATA_PREFIX`; manifest writes and release version allocation run under a process lock. Documented in `docs/RELIABILITY.md`.

## 3. B2 surface

S3-compatible API only, no b2-native calls. One `boto3` client in `repo/b2_client.py` with `Config(user_agent_extra="b2ai-cosmos-synthetic-data-releases", signature_version="s3v4")`, endpoint `https://s3.<B2_REGION>.backblazeb2.com` derived from `B2_REGION`.

Attribution token: `b2ai-cosmos-synthetic-data-releases`, used for both `user_agent_extra` and every `utm_content`. The root `package.json` `name` is `cosmos-synthetic-data-releases` so the token equals `b2ai-<package.json name>`; the workspace package scope stays `@cosmos-transfer-synthetic-robot-data`.

| Operation | Why |
|---|---|
| `get_object` | stage source clips to local disk, read run records and manifests, re-read release objects to verify checksums |
| `put_object` | store captures (seed CLI, with `sha256` metadata), control videos, labeled clips, the manifest, run records, generation logs, release manifests and `_SUCCESS.json` |
| `list_objects_v2` | list captures, runs and release versions (next `v<N>`, immutability check), and back the full-bucket explorer |
| `head_object` | read a capture's `sha256` metadata before download; `/health` probe |
| `copy_object` | copy a run's clips and controls into a new release prefix server-side, keeping their metadata |
| `delete_object` | delete an unpublished run's `synthetic/<run>/` objects only |
| presigned GET | inline playback of source, control and generated clips, and explorer downloads |

Key layout (`b2_key_prefix` / `DATA_PREFIX`: `robot-data/`):
- `robot-data/capture/<robot>/<session>/<clip>.mp4` (object metadata `sha256`, `source`, `license`)
- `robot-data/synthetic/<run>/run.json` (run record), `controls/<source-stem>.edge.mp4`, `clips/<clip_id>.mp4`, `manifest.jsonl`, `logs/generation.log`
- `robot-data/releases/<dataset>/v<N>/clips/`, `controls/`, `manifest.jsonl` (keys rewritten to release keys, original run keys kept as `run_output_key`), `_SUCCESS.json`

`robot`, `session`, `dataset` match `^[a-z0-9][a-z0-9-]{0,62}$`; `run_id` and `clip_id` are `<YYYYMMDDTHHMMSSZ>-<8 hex>`.

**Release immutability.** Version `N` is one above the highest existing `v<N>` (by listing). Publishing refuses if any object exists under the target prefix, writes every object first and `_SUCCESS.json` last, and a release without `_SUCCESS.json` is reported as incomplete, never listed as published. No endpoint or CLI command edits or deletes a release. `_SUCCESS.json`: `{dataset, version, run_id, created_at, generator, model, model_revision, object_count, objects: [{key, sha256, size_bytes}]}` covering every object in the release except itself. Bucket-level Object Lock is mentioned in `docs/SECURITY.md` as the stronger option; configuring it is out of scope.

### API endpoints (recorded once)

Kept unchanged: `GET /health`, `GET /metrics`, `GET /files`, `GET /files/stats`, `GET /files/{key}`, `GET /files/{key}/download`. Changed: `DELETE /files/{key}` (409 under `synthetic/` and `releases/`). Removed: every `/upload*` route.

| Path | Method | Request model | Response model |
|---|---|---|---|
| `/model` | GET | none | `ModelInfo` (generator `cosmos|stub`, generator_reason, code_repo, code_commit, components: `list[PinnedComponent]` (name, repo, revision, license, role), guardrails_enabled (always true), cuda_available, preset: `GenerationPreset`) |
| `/captures` | GET | query: robot?, session? | `list[CaptureClip]` (key, robot, session, name, size_bytes, sha256, license, source) |
| `/runs` | POST | `CreateRunRequest` (name?, robot, session, source_keys: `list[str]` 1..8, variations: `list[Variation]` 1..4 (prompt, negative_prompt?, seed)) | `RunRecord` (202) |
| `/runs` | GET | none | `list[RunSummary]` (run_id, name, status, generator, clip_count, created_at, finished_at?, released_as?) |
| `/runs/{run_id}` | GET | none | `RunRecord` (run_id, name, status `queued|staging|controls|generating|labeling|complete|failed`, generator, robot, session, sources, variations, preset, entries: `list[ManifestEntry]`, error?, log_key, replay_of?, released_as?, created_at, started_at?, finished_at?) |
| `/runs/{run_id}` | DELETE | none | `DeleteRunResponse` (run_id, deleted_keys); 409 when the run is queued, running or included in a release |
| `/runs/{run_id}/entries/{clip_id}/replay` | POST | none | `RunRecord` (202), a new one-clip run with `replay_of` set |
| `/releases` | POST | `PublishReleaseRequest` (dataset, run_id) | `ReleaseRecord` (201); 409 when the run is not `complete`, failed its guardrail gate, or has an entry missing lineage or labels |
| `/releases` | GET | query: dataset? | `list[ReleaseSummary]` (dataset, version, prefix, run_id, object_count, created_at, complete) |
| `/releases/{dataset}/v{version}` | GET | none | `ReleaseRecord` (dataset, version, prefix, success: the `_SUCCESS.json` content, entries: `list[ManifestEntry]`) |
| `/releases/{dataset}/v{version}/verify` | POST | none | `ReleaseVerification` (ok, checked, mismatches: `list[ChecksumMismatch]` (key, expected, actual), missing, unexpected) |

`ManifestEntry` (one per generated clip; the lineage record): schema_version, clip_id, run_id, source_key, source_sha256, source_license, prompt, negative_prompt, seed, controls: `list[ControlRef]` (type `edge`, key, sha256, control_weight, edge_threshold_preset), generator, model, model_revision, code_repo, code_commit, model_license, guidance, num_steps, resolution, width, height, fps, num_frames, duration_s, output_key, output_sha256, size_bytes, synthetic (always true), synthetic_label (`"synthetic"`), guardrail: (`passed` | `not-applicable-stub`), generation_seconds, replay_of?, created_at.

Rules: a run with an incomplete entry never reaches `complete`; replay copies source key, control key, prompt, negative prompt, seed and preset from the entry and refuses with 409 when the entry's model revision or code commit differs from the pinned ones; the replay result reports `output_sha256_matches` and the mean absolute pixel difference against the original (diffusion output is not guaranteed bit-identical across runs). A stub run publishes with `generator: stub` recorded in its manifest and `_SUCCESS.json`.

## 4. Key features

1. **Capture staging** (`/` Captures tab): list capture clips with checksum and license; stage to local disk with SHA-256 verification.
2. **Edge control extraction**: Canny edge video per source, stored under `synthetic/<run>/controls/` and passed to the model as its control.
3. **Guarded generation** (`/runs/new`, `/run`): fixed-seed variations with Cosmos-Transfer2.5-2B, guardrails on, one job at a time; a guardrail block fails the run before anything is labeled or published.
4. **Synthetic labels and lineage manifest**: MP4 container tags plus one manifest entry per clip with source, checksum, prompt, controls, model, revision, license and seed.
5. **Immutable releases** (`/`, `/release`): publish a complete run to `releases/<dataset>/v<N>/` with `_SUCCESS.json`, and verify every checksum on demand.
6. **Replay**: re-run one manifest entry with the same settings and compare the result.

Kept: Bucket explorer (`/files`), Settings (`/settings`), Metadata extraction.

### Provider and deployment

| Feature | Provider / model | deployment | Est. cost per full demo run | Key env var |
|---|---|---|---|---|
| Guarded generation, Replay | NVIDIA Cosmos-Transfer2.5-2B (edge) through the pinned upstream inference CLI and PyTorch | `local` (CUDA-only; stub generator elsewhere) | $0 in API fees; only the GPU host's hourly rate (a one-clip run of the fixture took about 20 minutes on an A100 80 GB, most of it model and guardrail load; denoising was about 8.6 minutes per clip) | `HF_TOKEN` (gated weights, one-time download) |
| Edge control extraction | OpenCV Canny | `local` (CPU) | $0 | none |

Core and local by definition: the open model on one GPU is the sample's point. No remote provider and no orchestration layer.

### Primary-entity lifecycle: `RunRecord` (a generation run)

| Verb | UI | Where |
|---|---|---|
| create | yes | `/runs/new` form |
| read | yes | Runs tab on `/` and `/run?id=` (status, log link, per-entry source / control / generated players, full manifest entry, labels read back from the MP4) |
| edit | **omitted** | not user-accessible because a run's sources, prompts, seeds and preset are its lineage; changing them after generation would make the manifest describe clips that were never generated. "Use these settings" on the run page opens `/runs/new` pre-filled instead. |
| delete | yes | run page, confirm dialog; only for unpublished, finished runs; deletes `synthetic/<run>/` |
| run | yes | Publish release (run page, dataset dialog), Replay entry (per entry on the run page), Verify release (release page) |

Releases are read-only by design (immutability), so they have list, detail and verify, and no edit or delete.

### Form UX conventions

New run (create) form:
- Selectors: `robot` (Select from `/captures`), `session` (Select, sessions of the chosen robot), `source_keys` (checkbox list of that session's clips, 1 to 8). Control type is fixed to Canny edge and the preset (guidance 3, 35 steps, keep input resolution, edge threshold `medium`, weight 1.0) is shown read-only from `/model`, because the sample keeps the trial settings.
- Free text: run name, per-variation prompt and optional negative prompt; number: per-variation seed. Variations are rows (1 to 4) with add/remove.
- Defaults as placeholder / `FormDescription` guidance, no autofill button: one source clip and one variation for a first run (about 20 minutes on an A100 including model load); seed placeholder `2025`; prompt placeholder "The same two robot arms folding blue fabric, under warm evening light"; name placeholder "first-run"; with the stub generator a hint says the run takes seconds and produces placeholder clips.

Publish dialog (run): `dataset` text matching the slug pattern, placeholder "robot-fabric-synthetic", hint "the next version number is assigned automatically; a release cannot be changed later".

Settings (edit, opens pre-filled): default dataset name (text), theme. Follows `settings-form.tsx`.

### Self-test

`live_tests/test_pipeline_stub_e2e.py` (marker `live`): against a B2 test bucket with the stub generator, under a unique `robot = selftest-<run id>`, in one pass:
1. Seed two tiny clips (ffmpeg `testsrc2`, generated at test time) with `seed-capture`; stage them; assert checksums verified, and that a corrupted local copy or missing `sha256` metadata fails staging.
2. Run with two variations; assert both control videos exist under `controls/` and match their manifest SHA-256.
3. Assert every manifest entry has every lineage field non-empty, `synthetic: true` and `synthetic_label`, and every MP4 carries the `synthetic` and `ai_generated` container tags.
4. Publish; assert `v1`, `_SUCCESS.json` written last and covering every object, and verify passes; a second publish of another run lands at `v2`; publishing to an existing prefix is refused.
5. Upload a tampered copy into a throwaway release under the test robot's dataset and assert verify reports the mismatch.
6. Replay one entry; assert it copies settings, sets `replay_of`, and (stub) `output_sha256_matches` is true.
7. Audit B2 standards (user agent string, endpoint from `B2_REGION`, `B2_*` names).
Cleanup deletes only keys under the test robot's capture prefix, its runs and its test dataset.

`live_tests/test_cosmos_gpu.py` (markers `live`, `gpu`, skipped without CUDA and `COSMOS_TRANSFER_DIR`): one real generation of the fixture clip at the trial preset through the API service layer, asserting guardrail pass lines, labels, a complete manifest entry and a publishable run; records peak GPU memory (`nvidia-smi` sampling), duration, resolution and generation seconds to `.local/gpu-validation.json` for the README table.

Unit tests (no GPU, no B2; in-memory object store fake and fake subprocess): key layout and id patterns; staging checksum failure; edge control frame count and size; label write/read on a tiny real MP4; manifest completeness validator (every missing field fails); guardrail gate (non-zero exit, block line, disabled line, missing pass line, `COSMOS_SMOKE` set, `--no-keep-going` present, `HF_HUB_OFFLINE=1` in the child env, commit mismatch, missing pinned snapshot); version allocation and the existing-prefix refusal; `_SUCCESS.json` coverage and verify mismatch; publish refused for failed or incomplete runs; delete refused for published runs; explorer 409 guard; pinned registry (40-hex revisions, licenses); `user_agent_extra` value. Every behavior test fails without the code it covers.

Scripts: `test:live` (stub e2e), `test:live:gpu`, `fixtures:fetch`, `gpu:setup`.

### Fixtures

`cosmos_data.py fetch-fixtures` downloads source clips from the pinned code repository's `assets/` at commit `45c6f0fb4c21d4bed8907a1e153326ad4b6686c0` (starting with `assets/robot_example/robot_input.mp4`, SHA-256 `a086d31adfaf96569a793f2a911ddb7bec56c992610eaf8b37519acadfd16608`, and its prompt file), verifies a pinned SHA-256 per file, and uploads them to `capture/<robot>/<session>/` with `sha256`, `source` and `license` metadata. The other robot clips in the upstream `assets/` tree are not used because their licensing is not stated separately, so the demo generates variations of the one clip. The fixture clip is also committed under `examples/cosmos-fixture-clip/` with its Apache-2.0 license text, so the demo works offline; `fetch-fixtures` checks it against the pinned SHA-256.

## 5. Doc transforms

- Rewrite: `README.md` (gen regions plus hand sections: how a clip is traced from release back to capture; Model and license table with every pinned revision; "The repository license does not cover the model weights; the NVIDIA Open Model License applies and requires the guardrails to stay enabled"; license notes for boto3, OpenCV, imageio-ffmpeg BSD-2-Clause and the bundled ffmpeg LGPL/GPL; fixture source and license table; Quickstart with the stub generator; "GPU reference run" table with the trial measurements from section 1 (instance type, model and code revision, clip duration, resolution, peak GPU memory, generation time); related samples), `ARCHITECTURE.md`, `AGENTS.md`, `CLAUDE.md`/`GEMINI.md`/copilot instructions (rename only), `PRODUCT.md`, `docs/app-workflows.md`, `docs/SECURITY.md` (guardrails cannot be disabled, gated weights and `HF_TOKEN`, no public bucket, release immutability and Object Lock note, explorer guard), `docs/RELIABILITY.md` (single writer, `_SUCCESS.json` last, incomplete-release detection, replay determinism limits), `docs/verification.md` (stub e2e, GPU test), `docs/features/file-browser.md` (titled Bucket explorer, guard), `docs/features/settings.md`.
- Delete: `docs/features/dashboard.md`. Kept with a "not applicable to this sample" note: `infra/vercel/README.md`, `infra/railway/README.md` (starter-kit runbooks the doc generator expects) and `docs/features/file-upload.md` (linked from the Vercel runbook).
- Keep: `docs/features/metadata-extraction.md`, `docs/design-system.md`, `docs/frontend-conventions.md`, `docs/dev-workflows.md`, `docs/setup-b2.md` (scoped-key guidance for the test bucket added), `_template.md`.
- Add: `docs/features/capture-staging.md`, `edge-controls.md`, `generation.md`, `lineage-manifest.md`, `releases.md`, `replay.md`, `dataset-library.md`, `infra/gpu-vm/README.md` (single NVIDIA A100 80 GB host: driver gate, `setup_cosmos.sh` clones and checks the pinned commit, `uv sync --python 3.10 --extra=cu128`, pins the Hugging Face snapshots, runs the API with `GENERATOR=cosmos`, SSH tunnel to the web UI, destroy the host when done).
- Related samples: the README links `wan-video-generation-archive` (generated video with prompts and seeds), `aistore-b2-cosmos-video-curation`, `mujoco-rollout-dataset` and `carla-sensor-data-lake`.

### Declared identity: `docs/exec-plans/sample.json`

`pnpm gen:docs` reads this file:

```json
{
  "$schema": "../../scripts/gen/sample.schema.json",
  "schema_version": 1,
  "name": "Cosmos Transfer Synthetic Robot Data",
  "slug": "cosmos-transfer-synthetic-robot-data",
  "package_scope": "@cosmos-transfer-synthetic-robot-data",
  "purpose": "Generate synthetic variations of real robot captures with NVIDIA Cosmos-Transfer2.5 on one GPU, with every guardrail enabled, and publish them to Backblaze B2 as immutable, checksummed dataset releases whose clips trace back to their source capture, control input and generation settings.",
  "tagline": "Synthetic robot video you can trace back to the real capture it came from.",
  "primary_entity": { "schema": "RunRecord", "singular": "run", "plural": "runs" },
  "features": [
    { "title": "Dataset Library", "route": "/", "doc": "docs/features/dataset-library.md", "summary": "captures, runs and releases under the sample's own prefix", "workflow_heading": "Find a Dataset" },
    { "title": "Capture Staging", "route": null, "doc": "docs/features/capture-staging.md", "summary": "stage robot captures from B2 and verify their SHA-256" },
    { "title": "Edge Controls", "route": null, "doc": "docs/features/edge-controls.md", "summary": "Canny edge control videos stored with each run" },
    { "title": "Guarded Generation", "route": "/runs/new", "doc": "docs/features/generation.md", "summary": "fixed-seed Cosmos-Transfer2.5-2B variations with all guardrails on", "workflow_heading": "Start a Run" },
    { "title": "Lineage Manifest", "route": "/run", "doc": "docs/features/lineage-manifest.md", "summary": "per-clip source, checksum, prompt, controls, model, revision, license, seed and synthetic label", "workflow_heading": "Inspect a Run" },
    { "title": "Immutable Releases", "route": "/release", "doc": "docs/features/releases.md", "summary": "versioned release prefixes with a SHA-256 for every object", "workflow_heading": "Publish and Verify a Release" },
    { "title": "Replay", "route": null, "doc": "docs/features/replay.md", "summary": "re-run one manifest entry with the same settings" },
    { "title": "Bucket Explorer", "route": "/files", "doc": "docs/features/file-browser.md", "summary": "browse, preview and download every object in the bucket", "workflow_heading": "Browse the Bucket" },
    { "title": "Metadata Extraction", "route": null, "doc": "docs/features/metadata-extraction.md", "summary": "image dimensions, EXIF, PDF info, checksums in the explorer" },
    { "title": "Settings", "route": "/settings", "doc": "docs/features/settings.md", "summary": "theme and default dataset name", "workflow_heading": "Change Preferences" }
  ],
  "b2_surface": [
    { "operation": "get_object", "why": "stage source clips, read run records and manifests, and re-read release objects to verify checksums" },
    { "operation": "put_object", "why": "store captures, control videos, labeled clips, manifests, logs and each release's _SUCCESS.json" },
    { "operation": "list_objects_v2", "why": "list captures, runs and release versions, and back the full-bucket explorer" },
    { "operation": "head_object", "why": "read a capture's recorded checksum before download, and the /health probe" },
    { "operation": "copy_object", "why": "copy a run's clips and controls into a new release prefix server-side" },
    { "operation": "delete_object", "why": "delete an unpublished run" },
    { "operation": "presigned GET", "why": "inline playback of source, control and generated clips, and explorer downloads" }
  ],
  "b2_key_prefix": "robot-data/",
  "stack": {
    "web": "Next.js 16, React 19, Tailwind v4, shadcn/ui, TanStack Query",
    "api": "FastAPI, Python 3.12+, boto3, Pydantic v2, OpenCV, imageio-ffmpeg; NVIDIA Cosmos-Transfer2.5 and PyTorch in a pinned Python 3.10 venv on the GPU host",
    "storage": "Backblaze B2 (S3-compatible API)",
    "package_manager": "pnpm workspaces"
  },
  "deployment_targets": [],
  "env_vars": [
    { "name": "B2_APPLICATION_KEY_ID", "required": true, "secret": true, "note": "B2 application key ID (**keyID** in the B2 console); use a key scoped to the test bucket" },
    { "name": "B2_APPLICATION_KEY", "required": true, "secret": true, "note": "B2 application key (**applicationKey**), shown once at creation" },
    { "name": "B2_BUCKET_NAME", "required": true, "secret": false, "note": "bucket unique name (**Bucket Unique Name** in the B2 console)" },
    { "name": "B2_REGION", "required": true, "secret": false, "note": "the region inside the bucket's **Endpoint** (`s3.<region>.backblazeb2.com`); the S3 endpoint is derived from it" },
    { "name": "B2_PUBLIC_URL_BASE", "required": false, "secret": false, "note": "public object base URL, only when the bucket is public; playback uses presigned links" },
    { "name": "DATA_PREFIX", "required": false, "secret": false, "note": "key prefix for captures, runs and releases (default `robot-data/`)" },
    { "name": "GENERATOR", "required": false, "secret": false, "note": "`auto` (Cosmos when a CUDA GPU and `COSMOS_TRANSFER_DIR` are present, else stub), `cosmos` or `stub`" },
    { "name": "COSMOS_TRANSFER_DIR", "required": false, "secret": false, "note": "checkout of cosmos-transfer2.5 at the pinned commit, created by `infra/gpu-vm/setup_cosmos.sh`" },
    { "name": "COSMOS_PYTHON", "required": false, "secret": false, "note": "Python 3.10 interpreter of the Cosmos venv (default `$COSMOS_TRANSFER_DIR/.venv/bin/python`)" },
    { "name": "HF_TOKEN", "required": false, "secret": true, "note": "Hugging Face read token from an account that accepted the gated NVIDIA model terms; needed once to download weights" },
    { "name": "HF_HOME", "required": false, "secret": false, "note": "local cache for the pinned model snapshots" },
    { "name": "STAGING_DIR", "required": false, "secret": false, "note": "local directory for staged clips and generation outputs (default `.local/staging`)" },
    { "name": "NEXT_PUBLIC_API_URL", "required": false, "secret": false, "note": "API origin when the web app runs on a different host; Next.js inlines it at build time" }
  ],
  "attribution_token": "b2ai-cosmos-synthetic-data-releases",
  "repo": { "org": "backblaze-b2-samples", "name": "cosmos-transfer-synthetic-robot-data" },
  "screenshots": []
}
```

## 6. Rename table

| From | To |
|---|---|
| `vibe-coding-starter-kit` (kebab: package.json name, workflow names, docs, CORS rule id, localStorage namespace via slug) | `cosmos-transfer-synthetic-robot-data` |
| `vibe_coding_starter_kit` (snake, if present) | `cosmos_transfer_synthetic_robot_data` |
| `Vibe Coding Starter Kit` (Title Case, `APP_NAME`, FastAPI title) | `Cosmos Transfer Synthetic Robot Data` |
| `@vibe-coding-starter-kit/web`, `@vibe-coding-starter-kit/shared` (and every `--filter`) | `@cosmos-transfer-synthetic-robot-data/web`, `@cosmos-transfer-synthetic-robot-data/shared` |
| `user_agent_extra="b2ai-oss-start"` and the kit attribution token / `utm_content` | `b2ai-cosmos-synthetic-data-releases` |
| `uploads/` key prefix | `robot-data/` |
| `backblaze-b2-samples/vibe-coding-starter-kit` repo URLs (clone, issues) | `backblaze-b2-samples/cosmos-transfer-synthetic-robot-data` |
| Service names (`vibe-coding-starter-kit-api`, `-web`, if present) | `cosmos-transfer-synthetic-robot-data-api`, `-web` |
| Starter kit screenshots in `docs/images/` | removed (`screenshots: []`) |

After the rename, the starter kit's name and attribution token appear only in the provenance line of this plan and in the README credits.

## 7. Third-party licenses

```
license: nvidia-cosmos/cosmos-transfer2.5 code (v1.5.4) | Apache-2.0 | https://github.com/nvidia-cosmos/cosmos-transfer2.5/blob/45c6f0fb4c21d4bed8907a1e153326ad4b6686c0/LICENSE | disclose
license: nvidia/Cosmos-Transfer2.5-2B weights | NVIDIA Open Model License | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ | disclose
license: nvidia/Cosmos-Predict2.5-2B tokenizer weights | NVIDIA Open Model License | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ | disclose
license: nvidia/Cosmos-Reason1-7B weights | NVIDIA Open Model License | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ | disclose
license: nvidia/Cosmos-Guardrail1 weights | NVIDIA Open Model License | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ | disclose
license: Qwen/Qwen3Guard-Gen-0.6B weights | Apache-2.0 | https://huggingface.co/Qwen/Qwen3Guard-Gen-0.6B | disclose
license: google/siglip-so400m-patch14-384 weights | Apache-2.0 | https://huggingface.co/google/siglip-so400m-patch14-384 | disclose
license: google/siglip2-so400m-patch16-naflex weights | Apache-2.0 | https://huggingface.co/google/siglip2-so400m-patch16-naflex | disclose
license: robot_example fixture clip (cosmos-transfer2.5 assets) | Apache-2.0 | https://github.com/nvidia-cosmos/cosmos-transfer2.5/tree/45c6f0fb4c21d4bed8907a1e153326ad4b6686c0/assets/robot_example | disclose
license: boto3 | Apache-2.0 | https://github.com/boto/boto3/blob/develop/LICENSE | disclose
license: opencv-python-headless (bundles FFmpeg under LGPL-2.1) | Apache-2.0 | https://github.com/opencv/opencv-python/blob/4.x/LICENSE.txt | disclose
license: imageio-ffmpeg | BSD-2-Clause | https://github.com/imageio/imageio-ffmpeg/blob/master/LICENSE | disclose
license: FFmpeg binary bundled by imageio-ffmpeg | GPL-2.0-or-later | https://ffmpeg.org/legal.html | disclose
license: PyTorch (Cosmos venv on the GPU host) | BSD-3-Clause | https://github.com/pytorch/pytorch/blob/main/LICENSE | disclose
```

Each weights license is read from the model card at the pinned revision; the NVIDIA Open Model License permits commercial use, requires the guardrails to stay enabled, and asks products built on Cosmos to state "Built on NVIDIA Cosmos" (README, notices and the UI footer). The FFmpeg line follows the bundled binary's `-version` output. Each generated release inherits the NVIDIA Open Model License notice in its manifest (`model_license`) and the README says so.
