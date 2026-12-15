<!-- last_verified: 2026-12-15 -->
# Feature: Lineage Manifest

## Purpose
Record, for every generated clip, everything needed to trace it back to its real capture and regenerate it, and mark it as synthetic both in the file and in the record.

## Used By
- UI: `/run?id=` (full entry, labels read back from the MP4), `/release` (entries)
- API: `RunRecord.entries`, `ReleaseRecord.entries`
- Files: `robot-data/synthetic/<run>/manifest.jsonl`, `robot-data/releases/<dataset>/v<N>/manifest.jsonl`

## Core Functions
- `app/service/manifest.py`: `label_tags`, `missing_lineage`, `assert_complete`
- `app/repo/mp4_labels.py`: `write_labels`, `read_labels`, `has_required_labels`
- `app/types/runs.py`: `ManifestEntry`, `ControlRef`

## Canonical Files
- Pattern exemplar: `services/api/app/types/runs.py` (`ManifestEntry`)

## Inputs
- The staged source (key, SHA-256, license), the control (`ControlRef`), the variation (prompt, negative prompt, seed), the generator's pins, the generated MP4

## Outputs
- One JSON line per clip with: `schema_version`, `clip_id`, `run_id`, `source_key`, `source_sha256`, `source_license`, `prompt`, `negative_prompt`, `seed`, `controls`, `generator`, `model`, `model_revision`, `code_repo`, `code_commit`, `model_license`, `guidance`, `num_steps`, `resolution`, `width`, `height`, `fps`, `num_frames`, `duration_s`, `output_key`, `output_sha256`, `size_bytes`, `synthetic` (always true), `synthetic_label` (`"synthetic"`), `guardrail` (`passed` or `not-applicable-stub`), `generation_seconds`, `container_tags`, `replay_of`, `created_at`; release copies add `run_output_key` and `controls[].run_key`
- MP4 container tags on every clip: `synthetic=true`, `ai_generated=true`, `synthetic_label=synthetic`, `generator`, `model`, `model_revision`, `seed`, `run_id`, `clip_id`, `comment`

## Flow
- Remux the generated file with `ffmpeg -c copy -movflags +faststart+use_metadata_tags -metadata k=v ...` (no re-encode; `use_metadata_tags` keeps custom keys in MP4).
- Read the tags back with `ffmpeg -f ffmetadata` and store what was read as `container_tags`.
- Hash the labeled file, upload it with `sha256` metadata, and build the entry.
- `assert_complete` rejects the run when any required field is empty, the synthetic label is missing, or the container tags lack `synthetic`, `ai_generated` and `synthetic_label`. A run with an incomplete entry never reaches `complete`. The check runs on the locally labeled clips before any of them is uploaded, so a failed run leaves nothing under its `clips/` prefix (`tests/test_pipeline_gates.py::test_incomplete_entry_uploads_no_clip`).

## Edge Cases
- Tag write or read-back fails -> run fails at `labeling`
- Older ffmpeg that drops custom tags -> read-back misses them -> run fails (never publishes an unlabeled clip)
- Values containing `=`, `;` or `#` -> escaped by ffmpeg, unescaped by `parse_ffmetadata`

## Verification
- Test files: `services/api/tests/test_manifest_and_gate.py`, `test_video_controls_labels.py`, `test_pipeline_releases.py`
- Required cases: every required field missing fails; missing labels fail; labels survive the remux and the video stream is unchanged
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_manifest_and_gate.py`
- Default pre-PR verify command: `pnpm verify`
- Pass criteria: every entry passes `missing_lineage` and every MP4 in B2 carries the three synthetic tags

## Related Docs
- [docs/features/releases.md](releases.md)
- [docs/features/replay.md](replay.md)
