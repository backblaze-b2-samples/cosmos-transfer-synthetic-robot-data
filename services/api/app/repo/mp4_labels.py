"""Synthetic-content labels in the MP4 container.

`write_labels` remuxes without re-encoding (`-c copy`) and writes the tags as
container metadata. `use_metadata_tags` makes the MP4 muxer keep arbitrary keys
(`synthetic`, `seed`, ...) instead of dropping everything outside the standard
iTunes atoms, and `faststart` moves the index to the front for browser playback.
`read_labels` reads them back with ffmpeg's ffmetadata output.
"""

from pathlib import Path

from app.repo.video import run_ffmpeg

REQUIRED_LABELS = ("synthetic", "ai_generated", "synthetic_label")


def write_labels(src: Path, dst: Path, tags: dict[str, str]) -> None:
    args = ["-v", "error", "-y", "-i", str(src), "-map", "0", "-c", "copy",
            "-movflags", "+faststart+use_metadata_tags"]
    for key, value in tags.items():
        args += ["-metadata", f"{key}={value}"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg([*args, str(dst)])


def _unescape(value: str) -> str:
    out, escaped = [], False
    for ch in value:
        if escaped:
            out.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        else:
            out.append(ch)
    return "".join(out)


def parse_ffmetadata(text: str) -> dict[str, str]:
    """Global tags from an ffmetadata document (stops at the first section)."""
    tags: dict[str, str] = {}
    for line in text.splitlines():
        if not line or line.startswith((";", "#")):
            continue
        if line.startswith("["):
            break
        key, sep, value = line.partition("=")
        if sep:
            tags[key.strip().lower()] = _unescape(value)
    return tags


def read_labels(path: Path) -> dict[str, str]:
    return parse_ffmetadata(run_ffmpeg(["-v", "error", "-i", str(path), "-f", "ffmetadata", "-"]))


def has_required_labels(tags: dict[str, str]) -> bool:
    return (tags.get("synthetic") == "true" and tags.get("ai_generated") == "true"
            and tags.get("synthetic_label") == "synthetic")
