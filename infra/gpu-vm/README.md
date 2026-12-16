# Run real generation on one GPU host

Cosmos-Transfer2.5 is CUDA-only, so real generation needs one NVIDIA GPU. The
reference host is a single NVIDIA A100 80 GB PCIe, driver 580.95.05 (peak 59,969 MiB in the
reference run recorded in the [README](../../README.md#results)). Everything else in the
sample runs anywhere with the stub generator.

A GPU host bills while it runs; destroy it when you are done.

## 1. Host requirements

The bootstrap script in section 2 installs the toolchain (git, git-lfs, ffmpeg,
build tools, Python 3.12, Node 20, pnpm 10 and [uv](https://docs.astral.sh/uv/)).
You provide what a script cannot:

- Ubuntu 22.04 (the reference host), one NVIDIA GPU: tested on an 80 GB A100
  (peak about 60 GB at the reference preset)
- NVIDIA driver **>= 570.124.06** (upstream requirement; the script checks it)
- Disk for the Hugging Face snapshots and the upstream venv (the Cosmos-Reason1-7B
  text encoder and the guardrail models are the largest downloads)
- A Hugging Face read token (`HF_TOKEN`) from an account that accepted the terms
  of `nvidia/Cosmos-Transfer2.5-2B`, `nvidia/Cosmos-Predict2.5-2B` and
  `nvidia/Cosmos-Guardrail1` in a browser. A valid token without accepted terms
  returns 403.
- A B2 bucket and application key ([docs/setup-b2.md](../../docs/setup-b2.md)).

## 2. Set up and run

```bash
git clone https://github.com/backblaze-b2-samples/cosmos-transfer-synthetic-robot-data
cd cosmos-transfer-synthetic-robot-data
HF_TOKEN=<token> sudo -E bash infra/gpu-vm/bootstrap.sh   # first run creates the env file and stops: add your B2 keys
HF_TOKEN=<token> sudo -E bash infra/gpu-vm/bootstrap.sh   # run it again after filling in the B2 keys
pnpm dev                                                  # web :3000 and API :8000, both bound to 127.0.0.1
```

`infra/gpu-vm/bootstrap.sh` is plain bash so that it runs before pnpm exists. It
refuses anything but Ubuntu 22.04, installs only what is missing, and is safe to
rerun. It then runs `pnpm gpu:setup` as the user who ran `sudo`, passing
`HF_TOKEN` through the environment without printing it. It does not install the
NVIDIA driver and never touches the env file. Pass `--prereqs-only` to install
the toolchain and stop before `pnpm gpu:setup`.

If you already have a filled env file on your machine, copy it to the repository
root on the host with `scp` before the first run. Setup keeps an existing env
file, so it skips the B2 stop; it rewrites only `GENERATOR`,
`COSMOS_TRANSFER_DIR` and `HF_HOME`.

`HF_TOKEN` is needed only during setup, to download the pinned snapshots.
Generation runs offline (`HF_HUB_OFFLINE=1`, see below), so the token does not
need to stay on the host.

`pnpm gpu:setup` (`scripts/gpu-setup.mjs`) is idempotent; rerun it at any time.
It:

1. runs `pnpm run setup` (API venv and web dependencies, repo-root env file);
2. stops until the B2 variables in that env file are filled in;
3. runs `infra/gpu-vm/setup_cosmos.sh`, which checks the driver version, clones
   `nvidia-cosmos/cosmos-transfer2.5` at tag `v1.5.4` into
   `COSMOS_TRANSFER_DIR` (default `~/cosmos-transfer2.5`) and refuses any commit
   other than `45c6f0fb4c21d4bed8907a1e153326ad4b6686c0`, runs
   `uv sync --python 3.10 --extra=cu128` there (the cu128 flash-attn wheel is
   cp310 only, so the upstream `.python-version` of 3.13 is not used), and
   downloads every pinned Hugging Face repo at its revision with the same `hf`
   CLI upstream uses, pointing `refs/main` of the three repos upstream loads
   without a revision (Qwen3Guard-Gen-0.6B, siglip-so400m-patch14-384,
   siglip2-so400m-patch16-naflex) at their pinned commits, then runs the
   offline check below;
4. writes `GENERATOR=cosmos`, `COSMOS_TRANSFER_DIR` and `HF_HOME` into the env
   file (only those three keys; secrets and every other line stay untouched);
5. seeds the pinned fixture clip (`pnpm fixtures:fetch`).

The pins are read from `services/api/app/config/cosmos.py`; the scripts hold no
copy of them.

**Offline generation.** At model load the pinned code calls
`uvx 'hf>=1.3.5' download <repo> --repo-type model --revision <sha> <file>`
(`cosmos_transfer2/_src/imaginaire/utils/checkpoint_db.py`, `_hf_download`).
Every run starts that process with `HF_HUB_OFFLINE=1` (the `hf` CLI reads only
the cached snapshots) and `UV_OFFLINE=1` (`uvx` reuses its cached tool
environment instead of asking PyPI). `setup_cosmos.sh` warms the uv tool cache
for that `hf>=1.3.5` requirement while online (the spec is a literal in the
pinned code, so it is warmed as is), then repeats the exact call for the edge
checkpoint with both variables set and fails if it does not resolve from the
caches. A real generation and a replay on one A100 80 GB PCIe host (driver 580.95.05,
2026-12-15) ran this path offline end to end: setup took 3 min 48 s, peak GPU memory
was 59,969 MiB, the Cosmos subprocess took 1,093.95 s (model and guardrail load
plus sampling) and one clip took 1,180.1 s of run wall time. `HF_TOKEN` may also be set in the env file instead of the shell.

Never set `COSMOS_SMOKE`: it disables the guardrails upstream, and the API
refuses to start while it is set.

## 3. Reach the UI

From your machine, open an SSH tunnel instead of exposing ports (the API has no
authentication):

```bash
ssh -N -L 3000:localhost:3000 -L 8000:localhost:8000 <user>@<gpu-host>
```

Then open `http://localhost:3000`. **New run** shows "cosmos" as the generator
and the pinned code commit in the preset card. A first run of one 4 s 640x480
clip and one variation takes about 20 minutes at the reference preset (1,180 s
measured, including model and guardrail load); longer or larger clips take proportionally longer and need
more GPU memory (see [Limits](../../README.md#limits)).

To record your own reference numbers instead of the README's:

```bash
pnpm test:live:gpu      # writes .local/gpu-validation.json
```

## 4. Troubleshooting

| Run fails with | Fix |
|---|---|
| `COSMOS_SMOKE is set` | unset it in the shell and the env file, then start `pnpm dev` (or the CLI command) again |
| `... is at commit <x>, expected 45c6f0fb4c21d4bed8907a1e153326ad4b6686c0` | re-clone, or `git -C $COSMOS_TRANSFER_DIR checkout 45c6f0fb4c21d4bed8907a1e153326ad4b6686c0` |
| `<repo>@<rev> is not in ...` or `refs/main is ...` | rerun `pnpm gpu:setup` with `HF_TOKEN` set |
| `guardrail gate failed` | the message names the clip, its seed and prompt, and the stage: if the prompt (or negative prompt) guardrail blocked it, change that prompt; if the video guardrail blocked it after generation (its prompt passed), change the seed or the prompt of that variation. Then start a new run; the run's generation log has the details. Guardrails cannot be turned off, and a run with several variations fails as a whole when one is blocked |
| `B2 refused <operation> under '<prefix>'` | the application key is scoped too narrowly; see [docs/setup-b2.md](../../docs/setup-b2.md#scope-the-key) |
| `offline check failed` at the end of setup | the uv or Hugging Face cache is incomplete; rerun `pnpm gpu:setup` online with `HF_TOKEN` set |
| `no CUDA GPU` or `COSMOS_TRANSFER_DIR is not set` | run on a GPU host prepared as above, or set `GENERATOR=stub` on a machine without CUDA |
| 403 during setup | accept the model terms on huggingface.co with the account behind `HF_TOKEN` |

## 5. Destroy the host

Stop `pnpm dev`, copy anything you want to keep from `.local/`, then destroy the
host from your cloud provider's console or CLI and confirm nothing is left
running or billed. Everything the runs produced is already in B2.
