"""Canny edge control videos, computed the way the pinned upstream does it.

Upstream (cosmos_transfer2/_src/transfer2/datasets/augmentors/control_input.py,
AddControlInputEdge) runs `cv2.Canny(frame, t_lower, t_upper)` on each RGB
frame with the preset thresholds and expands the single-channel map to three
channels. This module does the same, keeps the source's resolution, frame count
and frame rate, and encodes the result so the exact control the model used can
be stored in B2 next to the run.
"""

from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np

from app.repo.video import VideoInfo, iter_frames, probe, write_video


def edge_frames(frames: Iterator[np.ndarray], t_lower: int, t_upper: int) -> Iterator[np.ndarray]:
    for frame in frames:
        edges = cv2.Canny(frame, t_lower, t_upper)
        yield np.repeat(edges[:, :, None], 3, axis=2)


def extract_edge_control(src: Path, dst: Path, t_lower: int, t_upper: int) -> VideoInfo:
    """Write the edge control video for `src` to `dst`; return its info."""
    meta, frames = iter_frames(src)
    write_video(dst, edge_frames(frames, t_lower, t_upper), tuple(meta["size"]), float(meta["fps"]))
    return probe(dst)
