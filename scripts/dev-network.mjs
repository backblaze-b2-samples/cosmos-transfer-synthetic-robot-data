#!/usr/bin/env node
// Dev network policy for `pnpm dev`: who may reach the dev servers.
//
// Default is this machine only: the web dev server binds 127.0.0.1 and the
// API's dev CORS accepts only localhost / 127.0.0.1 origins. The API has no
// auth and can start GPU jobs and delete runs, so nothing on the network
// should reach it by default.
//
// DEV_ALLOW_PRIVATE_NETWORK=1 (in the shell or the repo-root env file) is the
// explicit opt-in: the web server binds all interfaces and private-network
// (RFC 1918) origins are accepted too. Public origins are never accepted.
//
// Usage: eval "$(node scripts/dev-network.mjs)"   (prints shell exports)

import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const LOOPBACK = "localhost|127\\.0\\.0\\.1";
const PRIVATE =
  "10(\\.[0-9]{1,3}){3}|192\\.168(\\.[0-9]{1,3}){2}|172\\.(1[6-9]|2[0-9]|3[01])(\\.[0-9]{1,3}){2}";

/** True only for an explicit opt-in value. */
export function allowsPrivateNetwork(value) {
  return ["1", "true", "yes"].includes(String(value ?? "").trim().toLowerCase());
}

/** Web bind host and API dev CORS regex for the given opt-in value. */
export function devNetwork(value) {
  const open = allowsPrivateNetwork(value);
  return {
    privateNetwork: open,
    webHost: open ? "0.0.0.0" : "127.0.0.1",
    corsRegex: `^http://(${open ? `${LOOPBACK}|${PRIVATE}` : LOOPBACK}):[0-9]+$`,
  };
}

/** The shell value wins; else a DEV_ALLOW_PRIVATE_NETWORK= line in the env file text. */
export function readOptIn(env, envFileText = "") {
  if (env.DEV_ALLOW_PRIVATE_NETWORK !== undefined) return env.DEV_ALLOW_PRIVATE_NETWORK;
  const line = envFileText.split(/\r?\n/).find((l) => /^\s*DEV_ALLOW_PRIVATE_NETWORK\s*=/.test(l));
  return line ? line.split("=").slice(1).join("=").trim().replace(/^["']|["']$/g, "") : "";
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const envFile = new URL("../" + ".env", import.meta.url);
  const text = existsSync(envFile) ? readFileSync(envFile, "utf8") : "";
  const net = devNetwork(readOptIn(process.env, text));
  process.stdout.write(
    `export DEV_ALLOW_PRIVATE_NETWORK='${net.privateNetwork ? "1" : "0"}'\n` +
      `export WEB_HOST='${net.webHost}'\n` +
      `export API_CORS_ORIGIN_REGEX='${net.corsRegex}'\n`,
  );
}
