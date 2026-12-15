// `pnpm dev` sets the API's dev-only CORS regex and the web bind host from
// scripts/dev-network.mjs. The API has no auth, so the default must accept only
// this machine; private-network origins need DEV_ALLOW_PRIVATE_NETWORK=1.
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { allowsPrivateNetwork, devNetwork, readOptIn } from "./dev-network.mjs";

const LOOPBACK = ["http://localhost:3000", "http://127.0.0.1:3001"];
const PRIVATE = ["http://192.168.1.20:3001", "http://10.0.0.5:3000", "http://172.20.3.4:3000"];
const PUBLIC = [
  "http://evil.example.com:3000",
  "http://8.8.8.8:3000",
  "http://172.40.0.1:3000",
  "http://127.0.0.1.evil.com:3000",
  "https://localhost:3000",
];

test("default dev network is localhost-only: web on 127.0.0.1, CORS loopback only", () => {
  const net = devNetwork(undefined);
  assert.equal(net.webHost, "127.0.0.1");
  const re = new RegExp(net.corsRegex);
  for (const o of LOOPBACK) assert.ok(re.test(o), o);
  for (const o of [...PRIVATE, ...PUBLIC]) assert.ok(!re.test(o), o);
});

test("DEV_ALLOW_PRIVATE_NETWORK=1 opts in to private-network origins, never public ones", () => {
  const net = devNetwork("1");
  assert.equal(net.webHost, "0.0.0.0");
  const re = new RegExp(net.corsRegex);
  for (const o of [...LOOPBACK, ...PRIVATE]) assert.ok(re.test(o), o);
  for (const o of PUBLIC) assert.ok(!re.test(o), o);
});

test("only explicit values opt in", () => {
  for (const v of ["1", "true", "YES"]) assert.ok(allowsPrivateNetwork(v), v);
  for (const v of [undefined, "", "0", "false", "no"]) assert.ok(!allowsPrivateNetwork(v), String(v));
});

test("the shell value wins over the env file", () => {
  assert.equal(readOptIn({}, "B2_REGION=x\nDEV_ALLOW_PRIVATE_NETWORK=1\n"), "1");
  assert.equal(readOptIn({ DEV_ALLOW_PRIVATE_NETWORK: "0" }, "DEV_ALLOW_PRIVATE_NETWORK=1"), "0");
  assert.equal(readOptIn({}, "# DEV_ALLOW_PRIVATE_NETWORK=1"), "");
});

test("dev.sh takes its CORS regex from dev-network.mjs, not a hardcoded one", () => {
  const devSh = readFileSync(new URL("./dev.sh", import.meta.url), "utf8");
  assert.match(devSh, /dev-network\.mjs/);
  assert.doesNotMatch(devSh, /API_CORS_ORIGIN_REGEX=/);
});

test("the CLI prints localhost-only exports when not opted in", () => {
  const out = execFileSync(process.execPath, [fileURLToPath(new URL("./dev-network.mjs", import.meta.url))], {
    env: { ...process.env, DEV_ALLOW_PRIVATE_NETWORK: "0" },
    encoding: "utf8",
  });
  assert.match(out, /export WEB_HOST='127\.0\.0\.1'/);
  assert.match(out, /export API_CORS_ORIGIN_REGEX='\^http:\/\/\(localhost\|127\\\.0\\\.0\\\.1\):\[0-9\]\+\$'/);
});
