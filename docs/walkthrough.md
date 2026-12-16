# Walkthrough

Follow these steps from a fresh clone to a published, checksummed dataset release whose clips trace back to their source capture, control input and generation settings. The test input is in [`examples/`](../examples/).

## 1. Set up and start the app

This installs the web app and the API, creates the repo-root env file and starts both services. Create the bucket and key first and put them in that env file: [setup-b2.md](setup-b2.md). Real generation with Cosmos-Transfer2.5, with every guardrail on, needs an NVIDIA GPU host prepared as described in [infra/gpu-vm/README.md](../infra/gpu-vm/README.md) (`sudo -E bash infra/gpu-vm/bootstrap.sh` on a fresh Ubuntu 22.04 host, which runs `pnpm gpu:setup`). On a machine without a CUDA GPU the API uses the stub generator instead: it produces placeholder clips in seconds and every other step below works the same way.

```bash
pnpm run setup
pnpm dev
```

**Expected:**

**In the terminal:**

- Setup finishes without errors and `pnpm dev` keeps running.

**In the app:**

- `http://localhost:3000` opens the "Dataset library".
- No "B2 not connected." banner shows once the keys are in the env file.

If a command fails, check the key values in the env file against [setup-b2.md](setup-b2.md), and see the [FAQ](../README.md#faq).

## 2. Seed the real robot capture

Captures reach B2 only through the CLI, which hashes the file and stores its SHA-256, source and license with it. Every later step checks against that recorded checksum. This uploads the example clip, a real recording of two robot arms folding fabric, as the session `fabric-01` of the robot `fixture-arms`. Run it in a second terminal from the repo root, with the app still running.

```bash
pnpm data seed-capture --robot fixture-arms --session fabric-01 --file examples/cosmos-fixture-clip/robot_input.mp4 --source "NVIDIA Cosmos-Transfer2.5 robot example" --license Apache-2.0
```

**Expected:**

**In the terminal:**

- The command reports the stored capture and exits without an error.

**In B2:**

- The object `robot-data/capture/fixture-arms/fabric-01/robot_input.mp4` exists in your bucket (`robot-data/` is the default `DATA_PREFIX`).

## 3. Find the capture in the library

Open "Dataset library", then the "Captures" tab, to see what a run can read.

**Expected:**

**In the app:**

- `fixture-arms` and `fabric-01` are listed with the clip, its size and the license `Apache-2.0`.
- The clip shows a recorded SHA-256, not "missing".

## 4. Start a run

A run turns the capture into synthetic variations. Click "New run", choose the robot `fixture-arms` and the session `fabric-01`, and tick the clip under "Source clips". Type a "Prompt" and a "Seed" for the one variation (the placeholders show an example: the fabric-folding prompt and seed `2025`) and read the fixed preset card: edge control, guidance, steps and the generator in use. Click "Start run".

On the stub the form shows "Stub generator active" and the run completes in seconds. With a GPU the card states that all guardrails are on, and the run takes much longer (see [Limits](../README.md#limits)).

**Expected:**

**In the app:**

- The run page opens and a live status line moves through staging the capture, extracting edge controls, generating and labeling clips.
- The run ends with the status "Complete".

**In B2:**

- A folder `robot-data/synthetic/<run-id>/` appears with `controls/`, `clips/`, `manifest.jsonl` and `logs/`. Keep this run id for step 5.

## 5. Inspect the clip and its lineage

On the run page, look at what one generated clip carries. Click "Show full manifest entry" to read the whole record.

**Expected:**

**In the app:**

- "Source SHA-256 verified" appears with the first characters of the hash: staging re-hashed the capture and it matched the checksum recorded in step 2.
- Three players sit side by side, "Source capture", "Edge control (model input)" and "Generated (labeled synthetic)", and each plays.
- The guardrail badge reads `passed` on a GPU run, or `not-applicable-stub` on a stub run, next to a badge with the seed.
- The labels read back from the MP4 include `synthetic=true` and `ai_generated=true`.
- The full manifest entry lists the source key, source checksum and license, the prompt, the seed, the control with its checksum, the model, its revision and the code commit.

## 6. Generate a second run with two variations

One capture can yield several clips. On the run page click "Use these settings", which opens the form with the same robot, session and clip. Change the first "Seed" to `7`, click "Add variation", give the new variation a different "Prompt" such as `The same two robot arms folding blue fabric, lit by cold blue factory light` and the "Seed" `99`, then click "Start run".

**Expected:**

**In the app:**

- The new run completes with two clips, each in its own card with its own seed.
- Both cards show the same edge control checksum: one control is made per source clip and every variation shares it.
- The two "Generated (labeled synthetic)" players show different results.

**In B2:**

- The new run's `manifest.jsonl` has one line per clip.

On a GPU host this run takes longer than step 4: about 20 minutes for the first variation (mostly one-time model and guardrail load, see [Limits](../README.md#limits)) and about 9 more for the second. If a guardrail blocks one variation, the run fails as a whole and the error names it; start a new run with a different seed for that variation.

## 7. Publish the run as a release

Publishing copies the clips and controls inside B2 (no video is re-uploaded) into a versioned prefix and writes `_SUCCESS.json` last. On the second run's page click "Publish release", type `robot-fabric-synthetic` in "Dataset", and click "Publish".

**Expected:**

**In the app:**

- The release page opens for `robot-fabric-synthetic`, version 1.
- "Clips and lineage" lists both clips, each with a "Released clip (labeled synthetic)" player, its seed and its guardrail result.

**In B2:**

- `robot-data/releases/robot-fabric-synthetic/v1/` holds `clips/`, `controls/`, `manifest.jsonl` and `_SUCCESS.json`.

## 8. Verify the release checksums

Re-read every object of the release from B2 and compare it with the SHA-256 recorded in `_SUCCESS.json`. On the release page click "Verify checksums".

**Expected:**

**In the app:**

- A "Release verified" alert reports how many objects were re-read, with no mismatched, missing or unexpected objects.

## 9. Trace a released clip back to its capture

Open "Bucket explorer" in the sidebar, expand `robot-data/releases/robot-fabric-synthetic/v1/`, and open `manifest.jsonl` from its row to preview or download it. Compare one line with the capture from step 2.

**Expected:**

**In the app:**

- Each line gives the clip's `run_output_key`, `source_key`, `source_sha256`, `source_license`, `prompt`, `seed` and its control with its own checksum.
- `source_key` and `source_sha256` match the capture seeded in step 2, and `seed` and `prompt` match what you set in step 6.
- Deleting any object under `robot-data/releases/` from the explorer is refused with "Delete refused": a release cannot be changed.
