import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

const SCRIPT_PATH = new URL("../infra/gpu-vm/bootstrap.sh", import.meta.url).pathname;

function hasCommand(name) {
  return spawnSync("sh", ["-c", `command -v ${name}`], { stdio: "ignore" }).status === 0;
}

/** Script text without comment lines. */
function codeOnly() {
  return readFileSync(SCRIPT_PATH, "utf8")
    .split("\n")
    .filter((line) => !line.trim().startsWith("#"))
    .join("\n");
}

/** Run the script against a fake /etc/os-release; it must stop before installing anything. */
function runWithOs(osRelease, args = []) {
  const dir = mkdtempSync(join(tmpdir(), "bootstrap-test-"));
  try {
    const file = join(dir, "os-release");
    writeFileSync(file, osRelease);
    return spawnSync("bash", [SCRIPT_PATH, ...args], {
      encoding: "utf8",
      env: { PATH: process.env.PATH, BOOTSTRAP_OS_RELEASE: file },
    });
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

const UBUNTU_2204 = 'ID=ubuntu\nVERSION_ID="22.04"\n';

test("--help prints usage and exits 0 on any OS", () => {
  const r = spawnSync("bash", [SCRIPT_PATH, "--help"], { encoding: "utf8" });
  assert.equal(r.status, 0);
  assert.match(r.stdout, /--prereqs-only/);
  assert.match(r.stdout, /sudo -E bash infra\/gpu-vm\/bootstrap\.sh/);
});

test("an unknown flag exits 2 with usage", () => {
  const r = runWithOs(UBUNTU_2204, ["--nope"]);
  assert.equal(r.status, 2);
  assert.match(r.stderr, /unknown option: --nope/);
  assert.match(r.stderr, /--prereqs-only/);
});

test("refuses Ubuntu 24.04", () => {
  const r = runWithOs('ID=ubuntu\nVERSION_ID="24.04"\n');
  assert.equal(r.status, 1);
  assert.match(r.stderr, /Ubuntu 22\.04/);
  assert.match(r.stderr, /24\.04/);
});

test("refuses another distribution", () => {
  const r = runWithOs('ID=debian\nVERSION_ID="12"\n');
  assert.equal(r.status, 1);
  assert.match(r.stderr, /Ubuntu 22\.04/);
  assert.match(r.stderr, /debian/);
});

test("refuses a missing os-release file", () => {
  const r = spawnSync("bash", [SCRIPT_PATH], {
    encoding: "utf8",
    env: { PATH: process.env.PATH, BOOTSTRAP_OS_RELEASE: "/nonexistent/os-release" },
  });
  assert.equal(r.status, 1);
  assert.match(r.stderr, /Ubuntu 22\.04/);
});

test("--prereqs-only is a valid flag: it reaches the OS check, not the usage error", () => {
  const r = runWithOs('ID=debian\nVERSION_ID="12"\n', ["--prereqs-only"]);
  assert.equal(r.status, 1);
  assert.doesNotMatch(r.stderr, /unknown option/);
});

test(
  "on Ubuntu 22.04 without root it prints the sudo -E command and exits 1",
  { skip: process.getuid?.() === 0 ? "running as root" : false },
  () => {
    const r = runWithOs(UBUNTU_2204, ["--prereqs-only"]);
    assert.equal(r.status, 1);
    assert.match(r.stderr, /root/);
    assert.match(r.stderr, /sudo -E bash infra\/gpu-vm\/bootstrap\.sh/);
  },
);

test("the script is valid bash", () => {
  const r = spawnSync("bash", ["-n", SCRIPT_PATH], { encoding: "utf8" });
  assert.equal(r.status, 0, r.stderr);
});

test(
  "the script passes shellcheck",
  { skip: hasCommand("shellcheck") ? false : "shellcheck not installed" },
  () => {
    const r = spawnSync("shellcheck", [SCRIPT_PATH], { encoding: "utf8" });
    assert.equal(r.status, 0, r.stdout + r.stderr);
  },
);

test("the script never reads or writes the env file (gpu:setup owns it)", () => {
  assert.doesNotMatch(codeOnly(), /\.env\b/);
});

test("the script never prints the Hugging Face token or traces commands", () => {
  const code = codeOnly();
  assert.doesNotMatch(code, /(echo|printf|say|warn|die)[^\n]*\$\{?HF_TOKEN/);
  assert.doesNotMatch(code, /set -[a-z]*x|bash -x/);
});
