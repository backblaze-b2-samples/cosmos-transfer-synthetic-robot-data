#!/usr/bin/env bash
# One command to prepare a fresh Ubuntu 22.04 GPU host, then run `pnpm gpu:setup`.
#
#   HF_TOKEN=<token> sudo -E bash infra/gpu-vm/bootstrap.sh
#
# Installs what the host needs before the repository's own setup can run:
#   apt packages   git git-lfs curl ffmpeg build-essential ca-certificates
#                  gnupg software-properties-common
#   Python 3.12    python3.12 python3.12-venv python3.12-dev (deadsnakes PPA)
#   Node 20        NodeSource setup_20.x
#   pnpm 10        npm install -g pnpm@10
#   uv             the official astral installer, into /usr/local/bin
# Each tool is skipped when a sufficient version is already present, so the
# script is safe to rerun. It does not install the NVIDIA driver.
#
# Then it runs `pnpm gpu:setup` from the repository root (as the user who ran
# sudo, not as root). HF_TOKEN is passed through the environment and is never
# printed. This script does not read or write the repository's env file:
# `pnpm gpu:setup` owns it.
#
# Options:
#   --prereqs-only   stop after the installs, before `pnpm gpu:setup`
#   -h, --help       show this help
#
# Test hook: BOOTSTRAP_OS_RELEASE points at an alternative os-release file.

set -euo pipefail

USAGE="Usage: sudo -E bash infra/gpu-vm/bootstrap.sh [--prereqs-only]

Prepares an Ubuntu 22.04 GPU host (git, git-lfs, ffmpeg, build tools, Python 3.12,
Node 20, pnpm 10, uv) and then runs 'pnpm gpu:setup'.

  --prereqs-only   stop after the installs, before 'pnpm gpu:setup'
  -h, --help       show this help

Pass the Hugging Face token through the environment: HF_TOKEN=<token> sudo -E bash ..."

say() { printf 'bootstrap: %s\n' "$*"; }
die() { printf 'bootstrap: %s\n' "$*" >&2; exit 1; }

prereqs_only=0
for arg in "$@"; do
  case "$arg" in
    --prereqs-only) prereqs_only=1 ;;
    -h | --help)
      printf '%s\n' "$USAGE"
      exit 0
      ;;
    *)
      printf 'bootstrap: unknown option: %s\n%s\n' "$arg" "$USAGE" >&2
      exit 2
      ;;
  esac
done

# --- Host checks -----------------------------------------------------------

os_release="${BOOTSTRAP_OS_RELEASE:-/etc/os-release}"
os_id=""
os_version=""
if [[ -r "$os_release" ]]; then
  # shellcheck disable=SC1090
  os_id="$(. "$os_release" && printf '%s' "${ID:-}")"
  # shellcheck disable=SC1090
  os_version="$(. "$os_release" && printf '%s' "${VERSION_ID:-}")"
fi
if [[ "$os_id" != "ubuntu" || "$os_version" != "22.04" ]]; then
  die "this script supports Ubuntu 22.04 only (found: ${os_id:-unknown} ${os_version:-unknown}). On another system, install the host requirements listed in infra/gpu-vm/README.md yourself and run 'pnpm gpu:setup'."
fi

if [[ "$(id -u)" -ne 0 ]]; then
  die "run this script as root, keeping your environment so HF_TOKEN reaches it: sudo -E bash infra/gpu-vm/bootstrap.sh"
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export DEBIAN_FRONTEND=noninteractive
apt_updated=0

# --- Helpers ---------------------------------------------------------------

apt_update_once() {
  if [[ "$apt_updated" -eq 0 ]]; then
    apt-get update -qq
    apt_updated=1
  fi
}

package_installed() {
  # shellcheck disable=SC2016
  dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q "install ok installed"
}

# Print the packages among the arguments that are not installed yet.
missing_packages() {
  local pkg
  for pkg in "$@"; do
    package_installed "$pkg" || printf '%s\n' "$pkg"
  done
}

apt_install_missing() {
  local missing
  mapfile -t missing < <(missing_packages "$@")
  if [[ "${#missing[@]}" -gt 0 ]]; then
    say "apt install: ${missing[*]}"
    apt_update_once
    apt-get install -y --no-install-recommends "${missing[@]}"
  fi
}

node_major() {
  node -p 'process.versions.node.split(".")[0]' 2>/dev/null || printf '0'
}

pnpm_major() {
  pnpm --version 2>/dev/null | cut -d. -f1 || printf '0'
}

# --- Installs --------------------------------------------------------------

say "base packages"
apt_install_missing git git-lfs curl ffmpeg build-essential ca-certificates gnupg software-properties-common
git lfs install --system --skip-repo >/dev/null

say "Python 3.12"
py_packages=(python3.12 python3.12-venv python3.12-dev)
if [[ "$(missing_packages "${py_packages[@]}" | wc -l)" -gt 0 ]]; then
  if ! grep -rqs "deadsnakes" /etc/apt/sources.list /etc/apt/sources.list.d; then
    add-apt-repository -y ppa:deadsnakes/ppa
    apt-get update -qq
    apt_updated=1
  fi
  apt_install_missing "${py_packages[@]}"
fi

say "Node 20"
if [[ "$(node_major)" -lt 20 ]]; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt_updated=1
  apt-get install -y --no-install-recommends nodejs
fi

say "pnpm 10"
if [[ "$(pnpm_major)" -lt 10 ]]; then
  npm install -g pnpm@10
fi

say "uv"
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh
fi
export PATH="/usr/local/bin:$PATH"

say "ready: node $(node --version), pnpm $(pnpm --version), $(python3.12 --version), $(uv --version)"

if [[ "$prereqs_only" -eq 1 ]]; then
  say "--prereqs-only: stopping before 'pnpm gpu:setup'"
  exit 0
fi

# --- Repository setup ------------------------------------------------------

cd "$REPO_ROOT"
target_user="${SUDO_USER:-root}"
status=0
if [[ "$target_user" != "root" ]]; then
  target_home="$(getent passwd "$target_user" | cut -d: -f6)"
  say "running 'pnpm gpu:setup' as $target_user"
  runuser -u "$target_user" -- env "HOME=$target_home" "USER=$target_user" "LOGNAME=$target_user" "PATH=$PATH" pnpm gpu:setup || status=$?
else
  say "running 'pnpm gpu:setup' as root"
  pnpm gpu:setup || status=$?
fi

if [[ "$status" -ne 0 ]]; then
  say "pnpm gpu:setup stopped (exit $status); read the message above, fix it, and run the same command again"
fi
exit "$status"
