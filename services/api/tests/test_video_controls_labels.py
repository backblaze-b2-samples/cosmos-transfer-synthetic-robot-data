"""Edge controls keep frame count and size; labels survive the remux."""

from app.config.cosmos import CANNY_THRESHOLDS, GENERATION_PRESET
from app.repo.edge_control import extract_edge_control
from app.repo.mp4_labels import has_required_labels, parse_ffmetadata, read_labels, write_labels
from app.repo.video import probe, video_stream_sha256
from tests.fakes import tiny_clip


def test_medium_preset_matches_upstream_thresholds():
    assert CANNY_THRESHOLDS["medium"] == (100, 200)
    edge = GENERATION_PRESET.edge
    assert (edge.preset_edge_threshold, edge.t_lower, edge.t_upper) == ("medium", 100, 200)


def test_edge_control_same_frames_and_size(tmp_path):
    src = tiny_clip(tmp_path / "src.mp4", seconds=1, size="96x64", rate=12)
    info = extract_edge_control(src, tmp_path / "edge.mp4", 100, 200)
    source = probe(src)
    assert (info.width, info.height, info.num_frames) == (96, 64, source.num_frames)
    assert info.fps == source.fps


def test_labels_write_and_read_back(tmp_path):
    src = tiny_clip(tmp_path / "src.mp4")
    out = tmp_path / "labeled.mp4"
    write_labels(src, out, {"synthetic": "true", "ai_generated": "true",
                            "synthetic_label": "synthetic", "seed": "2025",
                            "comment": "a=b; c#d"})
    tags = read_labels(out)
    assert has_required_labels(tags)
    assert tags["seed"] == "2025"
    assert tags["comment"] == "a=b; c#d"
    # Remux only: the video stream is untouched.
    assert video_stream_sha256(src) == video_stream_sha256(out)


def test_unlabeled_clip_has_no_labels(tmp_path):
    assert not has_required_labels(read_labels(tiny_clip(tmp_path / "x.mp4")))


def test_parse_ffmetadata_unescapes():
    text = ";FFMETADATA1\nsynthetic=true\ncomment=a\\=b\\;c\n[STREAM]\nfoo=bar\n"
    assert parse_ffmetadata(text) == {"synthetic": "true", "comment": "a=b;c"}
