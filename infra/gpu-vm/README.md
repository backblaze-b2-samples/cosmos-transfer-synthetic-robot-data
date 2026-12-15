# Run real generation on one GPU host

Cosmos-Transfer2.5 is CUDA-only, so real generation needs one NVIDIA GPU. The
reference host is a single NVIDIA A100 80 GB (peak 59,969 MiB in the reference
run recorded in the [README](../../README.md#results)). Everything else in the
sample runs anywhere with the stub generator.

Creating a paid GPU host is an explicit, human-approved action. Destroy it as
soon as the work ends.

## 1. Host requirements

- Ubuntu 22.04 (the reference host), one NVIDIA GPU with at least 80 GB of
  memory for the reference preset
- NVIDIA driver **>= 570.124.06** (upstream requirement; the script checks it)
- `git`, Node 20+ with pnpm 10+, Python 3.12, and
  [uv](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Disk for the Hugging Face snapshots and the upstream venv (the Cosmos-Reason1-7B
  text encoder and the guardrail models are the largest downloads)
- A Hugging Face read token (`HF_TOKEN`) from an account that accepted the terms
  of `nvidia/Cosmos-Transfer2.5-2B`, `nvidia/Cosmos-Predict2.5-2B` and
  `nvidia/Cosmos-Guardrail1` in a browser. A valid token without accepted terms
  returns 403.

## 2. Set up

```bash
git clone https://github.com/backblaze-b2-samples/cosmos-transfer-synthetic-robot-data
cd cosmos-transfer-synthetic-robot-data
pnpm run setup                         # API venv and web deps; add B2 keys to the repo-root env file
HF_TOKEN=<token> pnpm setup:cosmos     # infra/gpu-vm/setup_cosmos.sh
```

`setup_cosmos.sh`:

1. checks the driver version;
2. clones `nvidia-cosmos/cosmos-transfer2.5` at tag `v1.5.4` into
   `COSMOS_TRANSFER_DIR` (default `~/cosmos-transfer2.5`) and refuses any commit
   other than `45c6f0fb4c21d4bed8907a1e153326ad4b6686c0`;
3. runs `uv sync --python 3.10 --extra=cu128` there (the cu128 flash-attn wheel
   is cp310 only, so the upstream `.python-version` of 3.13 is not used);
4. downloads every pinned Hugging Face repo at its revision with the same `hf`
   CLI upstream uses, and points `refs/main` of the three repos upstream loads
   without a revision (Qwen3Guard-Gen-0.6B, siglip-so400m-patch14-384,
   siglip2-so400m-patch16-naflex) at their pinned commits.

The pins are read from `services/api/app/config/cosmos.py`; the script holds no
copy of them. It prints the three lines to add to the repo-root env file:

```
GENERATOR=cosmos
COSMOS_TRANSFER_DIR=/home/<user>/cosmos-transfer2.5
HF_HOME=/home/<user>/.cache/huggingface
```

Never set `COSMOS_SMOKE`: it disables the guardrails upstream, and the API
refuses every run while it is set.

## 3. Run and reach the UI

```bash
pnpm fixtures:fetch     # seeds the pinned fixture clip (or seed your own captures)
pnpm dev                # web :3000, API :8000, both bound to localhost
```

From your machine, open an SSH tunnel instead of exposing ports (the API has no
authentication):

```bash
ssh -N -L 3000:localhost:3000 -L 8000:localhost:8000 <user>@<gpu-host>
```

Then open `http://localhost:3000`. **New run** shows "cosmos" as the generator
and the pinned code commit in the preset card. A first run of one clip and one
variation takes about 10 minutes at the reference preset, plus the first model
load.

To record your own reference numbers instead of the README's:

```bash
pnpm test:live:gpu      # writes .local/gpu-validation.json
```

## 4. Troubleshooting

| Run fails with | Fix |
|---|---|
| `COSMOS_SMOKE is set` | unset it in the shell or env file and restart `pnpm dev` |
| `... is at commit <x>, expected 45c6f0f...` | re-clone, or `git -C $COSMOS_TRANSFER_DIR checkout 45c6f0fb4c21d4bed8907a1e153326ad4b6686c0` |
| `<repo>@<rev> is not in ...` or `refs/main is ...` | rerun `pnpm setup:cosmos` with `HF_TOKEN` set and `HF_HOME` matching the env file |
| `guardrail gate failed` | read the run's generation log; a blocked prompt needs a different prompt. Guardrails cannot be turned off |
| 403 during setup | accept the model terms on huggingface.co with the account behind `HF_TOKEN` |

## 5. Destroy the host

Stop `pnpm dev`, copy anything you want to keep from `.local/`, then destroy the
host from your cloud provider's console or CLI and confirm nothing is left
running or billed. Everything the runs produced is already in B2.
