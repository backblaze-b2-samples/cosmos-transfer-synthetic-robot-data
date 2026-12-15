<!-- last_verified: 2026-12-15 -->
# App Workflows

User journeys inside the application.

## Find a Dataset

- User opens `/` (Dataset library). Three tabs read everything under `DATA_PREFIX` (default `robot-data/`)
- **Captures**: real robot clips seeded with the CLI, grouped by robot and session, with size, the SHA-256 recorded at seed time and the license. A clip with no recorded checksum shows "missing" and cannot be used in a run
- **Runs**: newest first, with a live status badge, the generator (`cosmos` or `stub`), clip count and the release a run was published as. The tab keeps polling while any run is active
- **Releases**: one row per `<dataset> v<N>`. A version without `_SUCCESS.json` is labeled "Incomplete" and has no detail page
- Empty library: the Captures tab says to run `pnpm fixtures:fetch` (the pinned fixture clip) or `pnpm data seed-capture` (your own clips)
- See: [Dataset Library](features/dataset-library.md)

## Start a Run

- User clicks "New run" (or "Use these settings" on an existing run, which opens the form pre-filled with that run's inputs: robot, session, checked source clips and variations)
- Picks a robot, then a session (selectors filled from `/captures`), then 1 to 8 source clips (checkboxes). A robot with one session gets it picked, and a session with one usable clip gets it ticked
- Adds 1 to 4 variations: prompt, optional negative prompt (empty = upstream default), seed (a whole number from 0 to 2147483647). The form starts with one empty variation; the prompt and seed placeholders show an example (the fabric-folding prompt and the preset seed, 2025), and an empty prompt or seed is refused with the rule under the field
- The fixed preset is shown read-only: Canny edge `medium` (100/200), weight 1.0, guidance 3, 35 steps, input resolution kept, and the active generator's code pin. With Cosmos the card says guardrails are always on; with the stub it says no model runs and guardrails do not apply, and shows code `stub-v1` (what stub runs record)
- With the stub generator active, a notice says the run takes seconds and produces placeholder clips
- "Start run" sits in a bar pinned to the bottom of the window, so it stays in view on the long form
- Submit queues the run (202) and opens its page. One GPU job runs at a time; later runs wait as `queued`
- See: [Guarded Generation](features/generation.md)

## Inspect a Run

- `/run?id=<run_id>` polls every 2 seconds while the run moves through Queued, Staging captures, Extracting edge controls, Generating, Labeling clips. A live status line (`role="status"`, announced to screen readers) shows the stage, "clip i of N" while generating, and elapsed time for the stage and the whole run
- A failed run shows the recorded reason (checksum mismatch, preflight problem, guardrail gate) and still links its generation log
- Each generated clip shows three players side by side: the source capture, the edge control the model used, and the labeled synthetic clip (all presigned, inline)
- Above the players: "Source SHA-256 verified <hash>": staging re-hashed the capture and matched the checksum recorded at seed time (a mismatch fails the run)
- Under the players: the MP4 labels as read back from the container (`synthetic=true`, `ai_generated=true`, ...) and the full manifest entry
- "Replay" on an entry starts a one-clip run with the same source, control, prompts and seed; its page reports whether the video stream is identical and the mean pixel difference
- "Delete" (confirm dialog) removes an unpublished, finished run's `synthetic/<run>/` objects; captures are untouched
- See: [Lineage Manifest](features/lineage-manifest.md)

## Publish and Verify a Release

- On a complete, unpublished run, "Publish release" opens a dialog asking for a dataset name (pre-filled from Settings, else `<robot>-<session>-synthetic`; an invalid name shows the rule under the field and why Publish is disabled) and states that the next version number is assigned automatically and that a release cannot be changed later
- Publishing copies the clips and controls server-side into `releases/<dataset>/v<N>/`, writes the release manifest, then `_SUCCESS.json` last, and opens `/release?dataset=&version=`
- The release page lists every object with its size and SHA-256, and every clip with an inline player of the released MP4 (presigned, like the run page), its source, license and output license
- "Verify checksums" re-reads every object from B2 and reports mismatched, missing and unexpected keys
- A run that failed, is still running, or has an incomplete entry is refused with the reason
- See: [Immutable Releases](features/releases.md)

## Browse the Bucket

- `/files` (Bucket explorer) lists the 100 most recent objects of the whole bucket in a folder tree, with preview, download and detailed metadata
- Deleting an object under `robot-data/synthetic/` or `robot-data/releases/` is refused (409) with a message pointing to the Dataset library; other objects delete as usual
- See: [Bucket Explorer](features/file-browser.md)

## Change Preferences

- User opens `/settings`; the form opens pre-filled with the active theme and the stored default dataset name
- **Default dataset name**: empty or a slug; it pre-fills the Publish dialog
- **Theme**: applied when saved; the header toggle drives the same state
- Saving stores both in this browser; if storage is blocked, a warning says the name did not persist
- See: [Settings](features/settings.md)
