// `pnpm dev` points the web app at the API on localhost and sets the API's
// dev-only CORS regex. A page opened at 127.0.0.1 or at the Network URL next
// dev prints sends that origin, so the regex must accept it or every API call
// is refused and the New run form stays empty.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const devSh = readFileSync(new URL("./dev.sh", import.meta.url), "utf8");
const match = devSh.match(/API_CORS_ORIGIN_REGEX='([^']+)'/);
const regex = new RegExp(match[1]);

test("dev CORS regex accepts loopback and private-network dev origins", () => {
  for (const origin of [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://192.168.1.20:3001",
    "http://10.0.0.5:3000",
    "http://172.20.3.4:3000",
  ]) {
    assert.ok(regex.test(origin), origin);
  }
});

test("dev CORS regex refuses public and https origins", () => {
  for (const origin of ["http://evil.example.com:3000", "http://8.8.8.8:3000", "http://172.40.0.1:3000", "http://127.0.0.1.evil.com:3000"]) {
    assert.ok(!regex.test(origin), origin);
  }
});
