#!/usr/bin/env bash
# Prepare a CUDA host to run Cosmos-Transfer2.5 for this sample.
#
#   HF_TOKEN=... pnpm gpu:setup        # usual entry point: runs this script too
#   HF_TOKEN=... pnpm gpu:cosmos-setup # this script alone (after pnpm run setup)
#
# 1. Checks the NVIDIA driver (upstream requires >= 570.124.06).
# 2. Clones nvidia-cosmos/cosmos-transfer2.5 at tag v1.5.4 into
#    COSMOS_TRANSFER_DIR (default ~/cosmos-transfer2.5) and refuses any other
#    commit than the pinned one.
# 3. Creates its venv with `uv sync --python 3.10 --extra=cu128` (the cu128
#    flash-attn wheel is cp310 only, so the upstream .python-version is not used).
# 4. Downloads every Hugging Face repo the generator loads at its pinned
#    revision into HF_HOME, with the same `hf` CLI upstream uses, and points
#    `refs/main` of the repos upstream loads WITHOUT a revision at the pinned
#    commit. Generation then runs with HF_HUB_OFFLINE=1, so nothing unpinned
#    can be fetched.
# 5. Warms uv's tool cache for the `hf` CLI requirement the pinned code runs at
#    model load (`uvx 'hf>=1.3.5' download ...`, checkpoint_db.py
#    `_hf_download`), then repeats that exact call for one pinned checkpoint
#    file with HF_HUB_OFFLINE=1 and UV_OFFLINE=1 (the child process settings).
#    Setup fails if it does not resolve from the caches alone.
# The pins come from services/api/app/config/cosmos.py; nothing is duplicated here.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
API_PY="$REPO_ROOT/services/api/.venv/bin/python"
TARGET="${COSMOS_TRANSFER_DIR:-$HOME/cosmos-transfer2.5}"
MIN_DRIVER="570.124.06"
# Upstream: checkpoint_db.py `_hf_download` runs `uvx f"hf>={_MINIMUM_HF_CLI_VERSION}"`.
# The spec is a literal in the pinned code, so it is warmed as is, not pinned
# to an exact version: uvx at run time resolves this same string.
HF_CLI="hf>=1.3.5"

die() { echo "setup_cosmos: $*" >&2; exit 1; }
say() { echo "setup_cosmos: $*"; }

[ -x "$API_PY" ] || die "run 'pnpm run setup' first (needs $API_PY to read the pins)"
command -v git >/dev/null || die "git is required"
command -v uv >/dev/null || die "uv is required: curl -LsSf https://astral.sh/uv/install.sh | sh"
command -v nvidia-smi >/dev/null || die "nvidia-smi not found: this host has no NVIDIA driver"
[ -n "${COSMOS_SMOKE:-}" ] && die "COSMOS_SMOKE is set; it disables guardrails. Unset it."

driver="$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n1 | tr -d ' ')"
lowest="$(printf '%s\n%s\n' "$MIN_DRIVER" "$driver" | sort -V | head -n1)"
[ "$lowest" = "$MIN_DRIVER" ] || die "NVIDIA driver $driver is older than $MIN_DRIVER"
say "driver $driver, GPU: $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader | head -n1)"

read -r CODE_REPO CODE_TAG CODE_COMMIT < <(cd "$REPO_ROOT/services/api" && "$API_PY" -c \
  'from app.config.cosmos import COSMOS_CODE_REPO as r, COSMOS_CODE_TAG as t, COSMOS_CODE_COMMIT as c; print(r, t, c)')

if [ ! -d "$TARGET/.git" ]; then
  say "cloning $CODE_REPO@$CODE_TAG into $TARGET"
  GIT_LFS_SKIP_SMUDGE=1 git clone --quiet --depth 1 --branch "$CODE_TAG" "$CODE_REPO" "$TARGET"
fi
head="$(git -C "$TARGET" rev-parse HEAD)"
[ "$head" = "$CODE_COMMIT" ] || die "$TARGET is at $head, expected $CODE_COMMIT"
say "code at pinned commit $CODE_COMMIT"

(cd "$TARGET" && uv sync --python 3.10 --extra=cu128)
say "Cosmos venv ready: $TARGET/.venv/bin/python"

export HF_HOME="${HF_HOME:-$HOME/.cache/huggingface}"
HUB="$HF_HOME/hub"
[ -n "${HF_TOKEN:-}" ] || say "HF_TOKEN is not set: the gated NVIDIA repos will return 401/403"

say "warming the uv tool cache for $HF_CLI"
UV_OFFLINE=0 uvx "$HF_CLI" --help >/dev/null || die "uvx could not install $HF_CLI (network?)"

while IFS=$'\t' read -r repo rev pinned files; do
  say "fetching $repo@$rev"
  args=("$repo" --repo-type model --revision "$rev")
  if [ "$files" != "-" ]; then IFS=',' read -r -a list <<<"$files"; args+=("${list[@]}"); fi
  HF_HUB_OFFLINE=0 uvx "$HF_CLI" download "${args[@]}" --quiet >/dev/null \
    || die "download failed for $repo (gated? accept its terms with the HF_TOKEN account)"
  if [ "$pinned" = "0" ]; then
    ref_dir="$HUB/models--${repo//\//--}/refs"
    mkdir -p "$ref_dir"
    printf '%s' "$rev" >"$ref_dir/main"
    say "pinned refs/main of $repo to $rev"
  fi
done < <(cd "$REPO_ROOT/services/api" && "$API_PY" -c '
from app.config.cosmos import HF_PINS
for p in HF_PINS:
    print(p.repo, p.revision, int(p.pinned_upstream), ",".join(p.files) or "-", sep="\t")')

# Offline self-check: the exact call upstream makes at model load, for the
# first pinned checkpoint file, with the same offline settings as a real run.
read -r check_repo check_rev check_file < <(cd "$REPO_ROOT/services/api" && "$API_PY" -c '
from app.config.cosmos import HF_PINS
p = next(p for p in HF_PINS if p.files)
print(p.repo, p.revision, p.files[0])')
say "offline check: uvx $HF_CLI download $check_repo --revision $check_rev $check_file"
check_path="$(HF_HUB_OFFLINE=1 UV_OFFLINE=1 uvx "$HF_CLI" download "$check_repo" \
  --repo-type model --revision "$check_rev" "$check_file" --quiet)" \
  || die "offline check failed: generation would need the network. Rerun this script online"
[ -f "$check_path" ] || die "offline check returned '$check_path', which is not a file"
say "offline check passed: $check_path"

cat <<EOF

Cosmos-Transfer2.5 is ready. These lines select it (pnpm gpu:setup writes them
to the repo-root env file for you; when running this script alone, add them):

  GENERATOR=cosmos
  COSMOS_TRANSFER_DIR=$TARGET
  HF_HOME=$HF_HOME

Every generation runs with HF_HUB_OFFLINE=1 and UV_OFFLINE=1; the API refuses to start a run
if COSMOS_SMOKE is set or any pinned snapshot is missing.
EOF
