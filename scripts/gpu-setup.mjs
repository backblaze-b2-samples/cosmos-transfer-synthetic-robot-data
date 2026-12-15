#!/usr/bin/env node
// One command to prepare a CUDA host for real Cosmos-Transfer2.5 generation.
//
//   HF_TOKEN=<token> pnpm gpu:setup
//
// 1. `pnpm run setup` (API venv, web deps; creates the repo-root env file).
// 2. Stops if the B2 variables are still missing or placeholders: add them and
//    run this again (every step is idempotent).
// 3. infra/gpu-vm/setup_cosmos.sh (driver check, pinned clone, venv, pinned
//    Hugging Face snapshots), with COSMOS_TRANSFER_DIR and HF_HOME resolved here
//    so the script and the env file agree.
// 4. Writes GENERATOR, COSMOS_TRANSFER_DIR and HF_HOME into the env file. Only
//    those three keys are ever written; every other line, secrets included, is
//    left byte for byte as it was.
// 5. Seeds the pinned fixture clip (`pnpm fixtures:fetch`).

import { spawnSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const REPO_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ENV_FILE = resolve(REPO_ROOT, ".env");
const API_PYTHON = resolve(REPO_ROOT, "services/api/.venv/bin/python");
const B2_VARS_FILE = resolve(REPO_ROOT, "services/api/app/config/b2_required_vars.json");

/** The only keys this script may write. */
export const RUNTIME_KEYS = ["GENERATOR", "COSMOS_TRANSFER_DIR", "HF_HOME"];
export const BLOCK_HEADER = "# Cosmos runtime on this GPU host (written by pnpm gpu:setup)";

/** KEY=value lines, comments and blanks skipped, surrounding quotes removed. */
export function parseEnv(text) {
  const out = {};
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line || line.startsWith("#")) continue;
    const eq = line.indexOf("=");
    if (eq === -1) continue;
    let value = line.slice(eq + 1).trim();
    if (/^(["']).*\1$/.test(value)) value = value.slice(1, -1);
    out[line.slice(0, eq).trim()] = value;
  }
  return out;
}

/**
 * Set the runtime keys in env-file text. An existing `KEY=` line is replaced in
 * place; a missing key is appended under BLOCK_HEADER. Commented lines and every
 * other key are untouched, so running it twice gives the same text.
 */
export function upsertEnv(text, values) {
  for (const key of Object.keys(values)) {
    if (!RUNTIME_KEYS.includes(key)) {
      throw new Error(`gpu-setup writes only ${RUNTIME_KEYS.join(", ")}, not ${key}`);
    }
  }
  const pending = new Map(Object.entries(values));
  const lines = text.split("\n").map((line) => {
    const match = /^\s*([A-Z0-9_]+)\s*=/.exec(line);
    if (!match || !pending.has(match[1])) return line;
    const value = pending.get(match[1]);
    pending.delete(match[1]);
    return `${match[1]}=${value}`;
  });
  if (pending.size === 0) return lines.join("\n");
  while (lines.length && lines[lines.length - 1] === "") lines.pop();
  if (!lines.includes(BLOCK_HEADER)) lines.push("", BLOCK_HEADER);
  for (const [key, value] of pending) lines.push(`${key}=${value}`);
  return `${lines.join("\n")}\n`;
}

/** Process env wins, then the env file, then the setup script's defaults. */
export function resolveRuntime(processEnv, fileEnv, home = homedir()) {
  const pick = (key, fallback) => processEnv[key] || fileEnv[key] || fallback;
  return {
    GENERATOR: "cosmos",
    COSMOS_TRANSFER_DIR: pick("COSMOS_TRANSFER_DIR", join(home, "cosmos-transfer2.5")),
    HF_HOME: pick("HF_HOME", join(home, ".cache", "huggingface")),
  };
}

/** Required B2 variables that are missing or still placeholders. */
export function missingB2(fileEnv, contract) {
  return contract.required
    .filter((v) => !fileEnv[v.env] || fileEnv[v.env] === v.placeholder)
    .map((v) => v.env);
}

function fail(message) {
  console.error(`gpu:setup: ${message}`);
  process.exit(1);
}

function run(command, args, env = process.env) {
  console.log(`> ${[command, ...args].join(" ")}`);
  const result = spawnSync(command, args, { cwd: REPO_ROOT, stdio: "inherit", env });
  if (result.error) fail(`${command} could not start: ${result.error.message}`);
  if (result.status !== 0) process.exit(result.status ?? 1);
}

function main() {
  run(process.execPath, ["scripts/setup.mjs"]);
  if (!existsSync(ENV_FILE)) fail(`${ENV_FILE} was not created by setup`);

  const fileEnv = parseEnv(readFileSync(ENV_FILE, "utf8"));
  const missing = missingB2(fileEnv, JSON.parse(readFileSync(B2_VARS_FILE, "utf8")));
  if (missing.length) {
    fail(`set ${missing.join(", ")} in ${ENV_FILE} (docs/setup-b2.md), then run pnpm gpu:setup again`);
  }

  const runtime = resolveRuntime(process.env, fileEnv);
  const hfToken = process.env.HF_TOKEN || fileEnv.HF_TOKEN || "";
  run("bash", ["infra/gpu-vm/setup_cosmos.sh"], {
    ...process.env,
    COSMOS_TRANSFER_DIR: runtime.COSMOS_TRANSFER_DIR,
    HF_HOME: runtime.HF_HOME,
    ...(hfToken ? { HF_TOKEN: hfToken } : {}),
  });

  const before = readFileSync(ENV_FILE, "utf8");
  const after = upsertEnv(before, runtime);
  if (after !== before) writeFileSync(ENV_FILE, after);
  console.log(`gpu:setup: ${RUNTIME_KEYS.join(", ")} set in ${ENV_FILE}`);

  run(API_PYTHON, ["services/api/scripts/cosmos_data.py", "fetch-fixtures"]);
  console.log("gpu:setup: done. Start the app with `pnpm dev`.");
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main();
}
