<!-- gen:begin readme-header -->
# Cosmos Transfer Synthetic Robot Data

Synthetic robot video you can trace back to the real capture it came from. Generate synthetic variations of real robot captures with NVIDIA Cosmos-Transfer2.5 on one GPU, with every guardrail enabled, and publish them to Backblaze B2 as immutable, checksummed dataset releases whose clips trace back to their source capture, control input and generation settings.

Built for developers and AI coding agents: the scaffolding, the storage
wiring and the agent-facing docs are already done, so you start on your
app's own features instead of rebuilding the same shell. Storage is
**[Backblaze B2](https://www.backblaze.com/sign-up/ai-cloud-storage?utm_source=github&utm_medium=referral&utm_campaign=ai_artifacts&utm_content=b2ai-cosmos-synthetic-data-releases)**, integrated through the S3-compatible API.

**What you get out of the box:**
- Full-stack dashboard UI (Next.js 16, React 19, Tailwind v4, shadcn/ui, TanStack Query)
- Dataset Library: captures, runs and releases under the sample's own prefix
- Capture Staging: stage robot captures from B2 and verify their SHA-256
- Edge Controls: Canny edge control videos stored with each run
- Guarded Generation: fixed-seed Cosmos-Transfer2.5-2B variations with all guardrails on
- Lineage Manifest: per-clip source, checksum, prompt, controls, model, revision, license, seed and synthetic label
- Immutable Releases: versioned release prefixes with a SHA-256 for every object
- Replay: re-run one manifest entry with the same settings
- Bucket Explorer: browse, preview and download every object in the bucket
- Metadata Extraction: image dimensions, EXIF, PDF info, checksums in the explorer
- Settings: theme and default dataset name
- Backend with a strict layered architecture and structural tests (FastAPI, Python 3.12+, boto3, Pydantic v2, OpenCV, imageio-ffmpeg; NVIDIA Cosmos-Transfer2.5 and PyTorch in a pinned Python 3.10 venv on the GPU host)
- Agent-optimized docs: your AI coding agent can read the repo and start contributing immediately
<!-- gen:end readme-header -->

**Built on NVIDIA Cosmos.** Generation uses [NVIDIA Cosmos-Transfer2.5](https://github.com/nvidia-cosmos/cosmos-transfer2.5) models under the [NVIDIA Open Model License](https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/).

<!-- gen:begin readme-screenshots -->
## What it looks like

**Dataset library**: every synthetic run with its status, generator, clip count and the release it was published as.

![Dataset library listing Cosmos generation runs with status, clip count and release](docs/images/dataset-library.png)

**Captures**: the real robot captures staged in B2, each with its size, SHA-256 and license.

![Captures tab listing robot captures with size, SHA-256 and license](docs/images/captures.png)

**Run detail**: source capture, Canny edge control and the generated clip for one manifest entry, with the guardrail result and the synthetic tags read back from the MP4.

![Run page showing the source capture, Canny edge control and generated clip side by side with lineage tags](docs/images/run-detail.png)

**Release**: an immutable release prefix with the SHA-256 of every object, a checksum verify button and each clip's lineage.

![Release page listing the objects in _SUCCESS.json with SHA-256 and the released clip with its lineage](docs/images/release-detail.png)

**New run**: pick captures, describe each variation with a prompt and seed, and review the fixed generation preset before starting.

![New run form with robot, session, source clips, prompt, seed and the fixed generation preset](docs/images/new-run.png)
<!-- gen:end readme-screenshots -->

## Results

**Input vs. generated clip**: the fixture capture (left) next to a 4 s Cosmos-Transfer2.5-2B variation of it (right, seed 2025, guardrail passed). The generated MP4 is tagged `synthetic=true` in its container.

![Side-by-side animation: the input capture of two robot arms handling blue fabric on a couch on the left, and the Cosmos-Transfer2.5 generated variation with different lighting and textures on the right](docs/media/cosmos-input-vs-output.gif)

Full-quality files: [generated clip (MP4)](docs/media/cosmos-generated-clip.mp4) and [side-by-side comparison (MP4)](docs/media/cosmos-input-vs-output.mp4). Download them to play; GitHub does not stream repository MP4 files.

Every clip in a release traces back to the real capture it came from:

```
releases/<dataset>/v1/_SUCCESS.json     SHA-256 of every object in the release
  -> manifest.jsonl entry               clip_id, run_output_key, seed, prompt, model revision
    -> controls/<clip>.edge.mp4         the exact Canny control the model used (sha256)
    -> capture/<robot>/<session>/...    source_key + source_sha256 + source_license
```

Each MP4 also carries `synthetic=true`, `ai_generated=true` and its `run_id`, `clip_id` and `seed` as container tags.

**GPU reference run** (measured on 2026-12-15 on the fixture clip below, all guardrails on, trial preset: guidance 3, 35 steps, seed 2025, edge threshold `medium`):

| Item | Result |
|---|---|
| Hardware | NVIDIA A100 80GB PCIe, 12 vCPU, 120 GB RAM, Ubuntu 22.04, driver 580.95.05 |
| Setup | `pnpm gpu:setup`: 3 min 48 s on a fresh host (toolchain preinstalled) |
| Code / model | cosmos-transfer2.5 v1.5.4 and Cosmos-Transfer2.5-2B at the revisions under [License](#license) |
| Input / output | 640x480, 30 fps, 121 frames, 4.03 s (input resolution kept) |
| Peak GPU memory | 59,969 MiB of 81,920 MiB (`nvidia-smi`, 500 ms sampling) |
| Generation time | 1,093.95 s for the whole Cosmos subprocess: mostly one-time model and guardrail load; denoising was about 8.6 min per clip (35 steps at about 14.7 s/step, an earlier trial on the same hardware) |
| Run wall time | 1,180.1 s for one clip, staging to upload |

`pnpm test:live:gpu` repeats this measurement on your host.

Replaying that clip on the same host reproduced it closely, not bit-for-bit (mean absolute pixel difference 0.68 of 255, guardrail passed). Its release verified against B2 (`ok: true`, 3 objects).

## Why Backblaze B2

A synthetic dataset is only as trustworthy as its paper trail. B2 keeps captures, controls, clips, manifests and releases in one bucket, so any release can be re-verified byte for byte. Releases are server-side copies (`copy_object`), so publishing never re-uploads video, and B2's pricing keeps a growing archive of runs and versions affordable.

## Quick start

Needs Node 20+, pnpm 10+, Python 3.12 and a B2 bucket with an application key ([docs/setup-b2.md](docs/setup-b2.md)).

`pnpm run setup` installs dependencies and creates the repo-root env file for your B2 keys; then `pnpm fixtures:fetch` seeds the pinned fixture clip into your bucket. `pnpm dev` serves the app at http://localhost:3000, bound to this machine only.

```bash
git clone https://github.com/backblaze-b2-samples/cosmos-transfer-synthetic-robot-data
cd cosmos-transfer-synthetic-robot-data
pnpm run setup
pnpm fixtures:fetch
pnpm dev
```

Without a CUDA GPU the API uses the **stub generator**: open **New run**, pick `fixture-arms / fabric-01` and its clip, type a prompt and seed, and the run completes in seconds with placeholder clips handled exactly like model output. For real Cosmos-Transfer2.5 generation, prepare a GPU host with [infra/gpu-vm/README.md](infra/gpu-vm/README.md) (on a fresh Ubuntu 22.04 host, `HF_TOKEN=<token> sudo -E bash infra/gpu-vm/bootstrap.sh` installs the toolchain and runs `pnpm gpu:setup`); a first 4 s clip takes about 20 minutes on an A100, mostly model load (see [Limits](#limits)).

Step by step, from clone to verified release: [docs/walkthrough.md](docs/walkthrough.md).

Expected output: a run under `robot-data/synthetic/<run>/` (`controls/`, `clips/`, `manifest.jsonl`, `logs/`); after **Publish release**, `robot-data/releases/<dataset>/v1/` with `_SUCCESS.json`. To remove everything, delete only the prefix, never the bucket: `b2 rm --recursive --versions b2://<bucket>/robot-data/` ([B2 CLI](https://www.backblaze.com/docs/cloud-storage-command-line-tools)).

## When to use it

Use it when a few real robot captures must become a larger training set and every synthetic clip must stay auditable: capture, control, prompt, seed and exact model. It fits one GPU and one writer per bucket prefix. It does not train, schedule multi-GPU batches, use controls other than Canny edge, or run Isaac Sim; the guardrails cannot be disabled.

### Limits

- The generation preset is fixed: edge threshold `medium`, control weight 1.0, guidance 3, 35 steps, 93-frame chunks, input resolution kept.
- Model and guardrail load is paid once per run, so extra clips cost far less than the first. Longer or larger clips take longer and need more GPU memory.
- One GPU, one job at a time: runs queue in one in-process worker.

## FAQ

**What does it need to run?** The stub path needs only a laptop and a B2 bucket. Real generation needs one NVIDIA GPU with driver 570.124.06 or newer and a Hugging Face token from an account that accepted the gated NVIDIA model terms.

**What does it store in B2, and how do I delete it?** Everything lives under `DATA_PREFIX` (default `robot-data/`). Runs delete from their page; releases are immutable in the app, so use the cleanup command under [Quick start](#quick-start).

**Why did my run fail at "generating"?** Usually preflight (`COSMOS_SMOKE` set, wrong checkout, missing snapshot); the run page lists the reasons. Rerun `pnpm gpu:setup`.

**How do I use my own captures?** `pnpm data seed-capture --robot <robot> --session <session> --file clip.mp4 --source "<origin>" --license <license>`, then start a run from the UI.

## Core Features

<!-- gen:begin readme-core-features -->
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
<!-- gen:end readme-core-features -->

<!-- gen:begin readme-deploy-button -->
_This app does not ship a one-click deploy button._
<!-- gen:end readme-deploy-button -->

Full documentation: [docs/index.md](docs/index.md). Related samples: [wan-video-generation-archive](https://github.com/backblaze-b2-samples/wan-video-generation-archive), [aistore-b2-cosmos-video-curation](https://github.com/backblaze-b2-samples/aistore-b2-cosmos-video-curation), [mujoco-rollout-dataset](https://github.com/backblaze-b2-samples/mujoco-rollout-dataset), [carla-sensor-data-lake](https://github.com/backblaze-b2-samples/carla-sensor-data-lake). Built from the B2 vibe-coding starter kit.

## License

Code: [MIT](LICENSE). Model weights are under the NVIDIA Open Model License, which requires the guardrails to stay enabled. Each manifest records `model_license` per clip; training on a Cosmos-generated release inherits those terms, including the "Built on NVIDIA Cosmos" attribution in its `_SUCCESS.json`.

| Component | Revision | License |
|---|---|---|
| cosmos-transfer2.5 code (v1.5.4) | `45c6f0fb4c21d4bed8907a1e153326ad4b6686c0` | Apache-2.0 |
| nvidia/Cosmos-Transfer2.5-2B (edge) | `b67b64abda3801a9aceddbff2bdb86126c06db74` | NVIDIA Open Model License |
| nvidia/Cosmos-Predict2.5-2B (tokenizer) | `f176dc95b4a70f53ce01c4b302851595e7322b00` | NVIDIA Open Model License |
| nvidia/Cosmos-Reason1-7B | `3210bec0495fdc7a8d3dbb8d58da5711eab4b423` | NVIDIA Open Model License |
| nvidia/Cosmos-Guardrail1 | `d6d4bfa899a71454a700907664f3e88f503950cf` | NVIDIA Open Model License |
| Qwen/Qwen3Guard-Gen-0.6B | `fada3b2f655b89601929198343c94cd2f64d93cc` | Apache-2.0 |
| google/siglip-so400m-patch14-384 | `9fdffc58afc957d1a03a25b10dba0329ab15c2a3` | Apache-2.0 |
| google/siglip2-so400m-patch16-naflex | `cc24074f717b612951c2dead130904ab9b65a81e` | Apache-2.0 |

The fixture clip (Apache-2.0, from cosmos-transfer2.5) is committed under `examples/cosmos-fixture-clip/` ([ASSETS.md](ASSETS.md)). Other dependencies: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
