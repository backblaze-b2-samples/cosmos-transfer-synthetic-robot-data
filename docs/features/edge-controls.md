<!-- last_verified: 2026-12-15 -->
# Feature: Edge Controls

## Purpose
Derive the Canny edge video the model is conditioned on, and store it next to the run so the exact control behind every clip stays in B2.

## Used By
- API: runs inside every run, stage `controls`
- UI: "Edge control (model input)" player on `/run`

## Core Functions
- `app/repo/edge_control.py`: `extract_edge_control`, `edge_frames`
- `app/repo/video.py`: `iter_frames`, `write_video`, `probe`

## Canonical Files
- Pattern exemplar: `services/api/app/repo/edge_control.py`

## Inputs
- A staged source clip (local MP4)
- Thresholds of the upstream `medium` preset: lower 100, upper 200 (`CANNY_THRESHOLDS` in `app/config/cosmos.py`)

## Outputs
- `robot-data/synthetic/<run>/controls/<source-stem>.edge.mp4`, object metadata `sha256` and `source_key`
- A `ControlRef` (type `edge`, key, sha256, control_weight 1.0, preset `medium`) in every manifest entry made from that source

## Flow
- Decode each frame as RGB with imageio-ffmpeg's bundled ffmpeg.
- Run `cv2.Canny(frame, 100, 200)` on the RGB frame and expand the map to three channels, as the pinned upstream does in `cosmos_transfer2/_src/transfer2/datasets/augmentors/control_input.py` (`AddControlInputEdge`).
- Encode H.264 (yuv420p, CRF 18) at the source's resolution, frame count and frame rate.
- Upload, then pass that exact file to the model as `edge.control_path`, so the model never computes its own control on the fly.
- One control per source clip; every variation of that source shares it.
- A replay downloads the original entry's control and checks its SHA-256 instead of recomputing it.

## Edge Cases
- Unreadable source -> run fails at `controls` with the decoder message
- Replay control whose bytes no longer match the entry -> run fails with "checksum mismatch"

## Verification
- Test files: `services/api/tests/test_video_controls_labels.py`, `services/api/tests/test_pipeline_releases.py`
- Required cases: frame count, size and fps equal the source; `medium` thresholds equal upstream; one control per source
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_video_controls_labels.py`
- Default pre-PR verify command: `pnpm verify`
- Pass criteria: the stored control's SHA-256 equals the `ControlRef.sha256` in every entry

## Related Docs
- [docs/features/generation.md](generation.md)
- [ARCHITECTURE.md](../../ARCHITECTURE.md)
