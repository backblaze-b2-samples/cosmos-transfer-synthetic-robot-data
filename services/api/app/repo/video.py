"""Video decode, encode and probe through imageio-ffmpeg's bundled ffmpeg.

Using the bundled binary (not whatever `ffmpeg` is on PATH) keeps decoding and
encoding identical across machines, which is what makes the stub generator
deterministic and the edge controls reproducible.
"""

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import imageio_ffmpeg
import numpy as np


class VideoError(RuntimeError):
    """A video could not be read, written or inspected."""


@dataclass(frozen=True)
class VideoInfo:
    width: int
    height: int
    fps: float
    num_frames: int

    @property
    def duration_s(self) -> float:
        return round(self.num_frames / self.fps, 3) if self.fps else 0.0


def ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def iter_frames(path: Path) -> tuple[dict, Iterator[np.ndarray]]:
    """(meta, frames): RGB uint8 frames of shape (H, W, 3)."""
    try:
        reader = imageio_ffmpeg.read_frames(str(path), pix_fmt="rgb24")
        meta = next(reader)
    except Exception as e:  # imageio-ffmpeg raises bare IOError/RuntimeError
        raise VideoError(f"cannot read video {path.name}: {e}") from e
    width, height = meta["size"]

    def frames() -> Iterator[np.ndarray]:
        for raw in reader:
            yield np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 3)

    return meta, frames()


def probe(path: Path) -> VideoInfo:
    """Exact frame count by decoding (clips here are seconds long)."""
    meta, frames = iter_frames(path)
    count = sum(1 for _ in frames)
    width, height = meta["size"]
    return VideoInfo(width=width, height=height, fps=float(meta["fps"]), num_frames=count)


def write_video(path: Path, frames: Iterator[np.ndarray], size: tuple[int, int], fps: float) -> None:
    """Encode RGB frames to H.264 MP4 (yuv420p, CRF 18, no resizing)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = imageio_ffmpeg.write_frames(
        str(path), size, fps=fps, codec="libx264", pix_fmt_in="rgb24",
        pix_fmt_out="yuv420p", quality=None, macro_block_size=1,
        output_params=["-crf", "18", "-preset", "medium", "-threads", "1"],
        ffmpeg_log_level="error",
    )
    try:
        writer.send(None)
        for frame in frames:
            writer.send(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())
    except Exception as e:
        raise VideoError(f"cannot encode {path.name}: {e}") from e
    finally:
        writer.close()


def run_ffmpeg(args: list[str], *, capture: bool = True) -> str:
    """Run the bundled ffmpeg; return stdout. Raises VideoError on failure."""
    proc = subprocess.run([ffmpeg_exe(), "-hide_banner", "-nostdin", *args],
                          capture_output=capture, text=True, check=False)
    if proc.returncode != 0:
        raise VideoError(f"ffmpeg failed: {(proc.stderr or '').strip()[-500:]}")
    return proc.stdout


def video_stream_sha256(path: Path) -> str:
    """SHA-256 of the video packets only, so container tags do not count."""
    out = run_ffmpeg(["-v", "error", "-i", str(path), "-map", "0:v:0", "-c", "copy",
                      "-f", "hash", "-hash", "sha256", "-"])
    line = out.strip().splitlines()[-1] if out.strip() else ""
    if not line.upper().startswith("SHA256="):
        raise VideoError(f"no stream hash for {path.name}")
    return line.split("=", 1)[1].lower()


def mean_abs_pixel_diff(a: Path, b: Path) -> float:
    """Mean |a - b| over all decoded pixels (0 to 255); inf on shape mismatch."""
    _, fa = iter_frames(a)
    _, fb = iter_frames(b)
    total, count = 0.0, 0
    for x, y in zip(fa, fb, strict=False):
        if x.shape != y.shape:
            return float("inf")
        total += float(np.abs(x.astype(np.int16) - y.astype(np.int16)).sum())
        count += x.size
    if probe(a).num_frames != probe(b).num_frames:
        return float("inf")
    return round(total / count, 4) if count else float("inf")
