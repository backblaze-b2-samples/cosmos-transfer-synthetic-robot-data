import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  BLOCK_HEADER,
  missingB2,
  parseEnv,
  resolveRuntime,
  upsertEnv,
} from "./gpu-setup.mjs";

const RUNTIME = {
  GENERATOR: "cosmos",
  COSMOS_TRANSFER_DIR: "/home/ubuntu/cosmos-transfer2.5",
  HF_HOME: "/home/ubuntu/.cache/huggingface",
};

const ENV_TEXT = [
  "B2_APPLICATION_KEY_ID=example-key-id",
  "B2_APPLICATION_KEY=example-application-key",
  "B2_BUCKET_NAME=example-bucket",
  "# GENERATOR=auto",
  "HF_TOKEN=example-token",
  "",
].join("\n");

test("appends the runtime keys once and is idempotent", () => {
  const once = upsertEnv(ENV_TEXT, RUNTIME);
  assert.equal(upsertEnv(once, RUNTIME), once);
  assert.equal(once.split("\n").filter((l) => l === BLOCK_HEADER).length, 1);
  assert.deepEqual(
    Object.fromEntries(Object.keys(RUNTIME).map((k) => [k, parseEnv(once)[k]])),
    RUNTIME,
  );
});

test("leaves secrets and commented lines byte for byte", () => {
  const out = upsertEnv(ENV_TEXT, RUNTIME);
  assert.ok(out.startsWith(ENV_TEXT.trimEnd()));
  assert.ok(out.includes("# GENERATOR=auto\n"));
  assert.equal(parseEnv(out).HF_TOKEN, "example-token");
});

test("replaces an existing runtime line in place", () => {
  const out = upsertEnv("GENERATOR=stub\nB2_BUCKET_NAME=b\n", RUNTIME);
  assert.ok(out.startsWith("GENERATOR=cosmos\nB2_BUCKET_NAME=b\n"));
});

test("refuses to write any key outside the runtime keys", () => {
  assert.throws(() => upsertEnv(ENV_TEXT, { B2_APPLICATION_KEY: "x" }), /writes only/);
  assert.throws(() => upsertEnv(ENV_TEXT, { HF_TOKEN: "x" }), /writes only/);
});

test("runtime paths: process env, then env file, then defaults", () => {
  assert.deepEqual(resolveRuntime({}, {}, "/h"), {
    GENERATOR: "cosmos",
    COSMOS_TRANSFER_DIR: "/h/cosmos-transfer2.5",
    HF_HOME: "/h/.cache/huggingface",
  });
  const r = resolveRuntime({ HF_HOME: "/p" }, { HF_HOME: "/f", COSMOS_TRANSFER_DIR: "/c" }, "/h");
  assert.equal(r.HF_HOME, "/p");
  assert.equal(r.COSMOS_TRANSFER_DIR, "/c");
});

test("stops on missing or placeholder B2 variables", () => {
  const contract = JSON.parse(
    readFileSync(new URL("../services/api/app/config/b2_required_vars.json", import.meta.url)),
  );
  const missing = missingB2(parseEnv(ENV_TEXT + "B2_REGION=your-b2-region\n"), contract);
  assert.deepEqual(missing, ["B2_REGION"]);
});

test("package.json exposes the command", () => {
  const pkg = JSON.parse(readFileSync(new URL("../package.json", import.meta.url)));
  assert.equal(pkg.scripts["gpu:setup"], "node scripts/gpu-setup.mjs");
});
