"""Manifest completeness and the guardrail gate."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.config.cosmos import LOG_PASS_PROMPT, LOG_PASS_VIDEO
from app.repo.generators import GenerationOutcome
from app.service.errors import GuardrailError
from app.service.guardrail import evaluate, split_by_clip
from app.service.manifest import OPTIONAL_FIELDS, missing_lineage
from app.types import ControlRef, ManifestEntry

TAGS = {"synthetic": "true", "ai_generated": "true", "synthetic_label": "synthetic"}


def entry(**over) -> ManifestEntry:
    data = dict(
        clip_id="c", run_id="r", source_key="k", source_sha256="a" * 64, source_license="L",
        prompt="p", negative_prompt="n", seed=0,
        controls=[ControlRef(key="ck", sha256="b" * 64, control_weight=1.0,
                             edge_threshold_preset="medium")],
        generator="cosmos", model="m", model_revision="r" * 40, code_repo="repo",
        code_commit="c" * 40, model_license="lic", guidance=3, num_steps=35, resolution="720",
        width=640, height=480, fps=30.0, num_frames=121, duration_s=4.03, output_key="o",
        output_sha256="d" * 64, size_bytes=10, guardrail="passed", generation_seconds=1.0,
        container_tags=dict(TAGS), created_at=datetime.now(UTC))
    data.update(over)
    return ManifestEntry(**data)


def test_complete_entry_has_nothing_missing():
    assert missing_lineage(entry()) == []


REQUIRED_STRINGS = [f for f, info in ManifestEntry.model_fields.items()
                    if f not in OPTIONAL_FIELDS and info.annotation is str]


def test_required_string_fields_are_discovered():
    assert {"source_key", "source_sha256", "prompt", "model_revision", "output_sha256",
            "model_license", "code_commit"} <= set(REQUIRED_STRINGS)


@pytest.mark.parametrize("field", REQUIRED_STRINGS)
def test_every_missing_string_field_fails(field):
    assert field in missing_lineage(entry(**{field: ""}))


def test_missing_controls_and_control_fields_fail():
    assert "controls" in missing_lineage(entry(controls=[]))
    bad = ControlRef(key="", sha256="", control_weight=1.0, edge_threshold_preset="medium")
    missing = missing_lineage(entry(controls=[bad]))
    assert "controls[0].key" in missing and "controls[0].sha256" in missing


def test_missing_container_labels_fail():
    assert any("container_tags" in m for m in missing_lineage(entry(container_tags={})))


@pytest.mark.parametrize("change", [{"synthetic": False}, {"synthetic_label": "real"}],
                         ids=["synthetic-false", "wrong-synthetic-label"])
def test_entry_not_labeled_synthetic_fails(change):
    # model_copy skips the Literal validation, as the pipeline and publish do.
    assert "synthetic label" in missing_lineage(entry().model_copy(update=change))


def outcome(log: str, clips=("c1", "c2"), code=0) -> GenerationOutcome:
    return GenerationOutcome(exit_code=code, log_text=log,
                             outputs={c: Path(f"/nonexistent/{c}.mp4") for c in clips})


def good_log(clips=("c1", "c2")) -> str:
    return "".join(f"[{i}/2] Processing sample {c}\n{LOG_PASS_PROMPT}\n"
                   f"Passed guardrail on negative prompt\n{LOG_PASS_VIDEO}\n"
                   for i, c in enumerate(clips, 1))


def test_gate_passes_with_all_pass_lines():
    assert evaluate("cosmos", outcome(good_log()), ["c1", "c2"]) == "passed"


@pytest.mark.parametrize("log, code, why", [
    (good_log(), 1, "exited with code 1"),
    (good_log() + "CRITICAL Guardrail blocked generation. Prompt: x\n", 0, "blocked"),
    (good_log() + "WARNING Guardrail checks on video are disabled\n", 0, "disabled"),
    (good_log().replace(LOG_PASS_VIDEO, "", 1), 0, "c1 lacks"),
    ("[1/2] Processing sample c1\n" + LOG_PASS_PROMPT + "\n", 0, "lacks"),
])
def test_gate_fails(log, code, why):
    with pytest.raises(GuardrailError, match=why):
        evaluate("cosmos", outcome(log, code=code), ["c1", "c2"])


def test_negative_prompt_line_is_not_a_prompt_pass():
    log = "Processing sample c1\nPassed guardrail on negative prompt\n" + LOG_PASS_VIDEO + "\n"
    with pytest.raises(GuardrailError):
        evaluate("cosmos", outcome(log, clips=("c1",)), ["c1"])


def test_gate_fails_on_missing_output():
    with pytest.raises(GuardrailError, match="no output"):
        evaluate("cosmos", outcome(good_log(), clips=("c1",)), ["c1", "c2"])


def test_stub_is_not_applicable_but_still_needs_outputs():
    assert evaluate("stub", outcome("", clips=("c1",)), ["c1"]) == "not-applicable-stub"
    with pytest.raises(GuardrailError):
        evaluate("stub", outcome("", clips=()), ["c1"])


def test_split_by_clip_ignores_unknown_names():
    log = "Processing sample zz\nx\nProcessing sample c1\ny\n"
    assert split_by_clip(log, ["c1"]) == {"c1": "Processing sample c1\ny"}


# Per-clip diagnosis. The block lines are the exact strings the pinned
# cosmos_transfer2/inference.py writes (see config/cosmos.py).
PROMPT_BLOCK = "CRITICAL Guardrail blocked generation. Prompt: some prompt\n"
NEGATIVE_BLOCK = "CRITICAL Guardrail blocked generation. Negative prompt: some negative\n"
VIDEO_BLOCK = ("Running guardrail check on video...\nTraceback (most recent call last):\n"
               "Exception: Guardrail blocked video2world generation.\n")


def gate_message(log: str, clips=("c1", "c2"), code=1, **kwargs) -> str:
    with pytest.raises(GuardrailError) as raised:
        evaluate("cosmos", outcome(log, clips=clips, code=code), list(clips), **kwargs)
    return raised.value.detail


def video_blocked_log() -> str:
    """c1 passes everything; c2 passes both prompt checks, then the video guardrail blocks."""
    return (good_log(("c1",)) + "[2/2] Processing sample c2\n" + LOG_PASS_PROMPT + "\n"
            "Passed guardrail on negative prompt\n" + VIDEO_BLOCK)


def test_video_block_after_prompt_pass_names_the_video_guardrail():
    msg = gate_message(video_blocked_log(), clips=("c1", "c2"))
    assert "the video guardrail blocked clip c2 after generation (its prompt passed)" in msg
    assert "change the seed or prompt of that variation and start a new run" in msg
    # The old message claimed the prompt line was missing too, and never named the stage.
    assert "prompt and video" not in msg and "prompt guardrail pass" not in msg
    assert "c1" not in msg


def test_prompt_block_names_the_prompt_guardrail():
    log = good_log(("c1",)) + "[2/2] Processing sample c2\n" + PROMPT_BLOCK
    msg = gate_message(log)
    assert "the prompt guardrail blocked clip c2 before generation" in msg
    assert "change the prompt of that variation and start a new run" in msg
    assert "video guardrail" not in msg


def test_negative_prompt_block_names_the_negative_prompt():
    log = good_log(("c1",)) + "[2/2] Processing sample c2\n" + LOG_PASS_PROMPT + "\n" + NEGATIVE_BLOCK
    msg = gate_message(log)
    assert "the negative prompt guardrail blocked clip c2 before generation" in msg
    assert "change the negative prompt of that variation and start a new run" in msg


def test_missing_clip_section_says_the_clip_was_not_processed():
    msg = gate_message(good_log(("c1",)), code=0)
    assert "clip c2 has no log section" in msg and "c1" not in msg


def test_only_the_missing_check_is_named():
    only_video = "Processing sample c1\n" + LOG_PASS_PROMPT + "\n"
    assert "clip c1 lacks the video guardrail pass line" in gate_message(only_video, ("c1",), 0)
    only_prompt = "Processing sample c1\n" + LOG_PASS_VIDEO + "\n"
    assert "clip c1 lacks the prompt guardrail pass line" in gate_message(only_prompt, ("c1",), 0)
    neither = "Processing sample c1\nunrelated\n"
    assert "clip c1 lacks the prompt and video guardrail pass lines" in gate_message(
        neither, ("c1",), 0)


def test_message_shows_which_variation_was_blocked():
    msg = gate_message(video_blocked_log(), variations={"c1": (7, "first"), "c2": (99, "blue fabric")})
    assert 'clip c2 (seed 99, prompt "blue fabric")' in msg and "first" not in msg


def test_long_prompt_is_shortened_in_the_message():
    msg = gate_message(video_blocked_log(), variations={"c2": (99, "word " * 40)})
    assert "..." in msg and len(msg) < 400


def test_unattributed_block_line_still_fails_the_gate():
    # A block line outside every clip section cannot be pinned to a stage.
    msg = gate_message("CRITICAL Guardrail blocked generation. Prompt: x\n" + good_log(), code=0)
    assert "a guardrail blocked generation" in msg


def test_stub_failure_message_is_unchanged():
    with pytest.raises(GuardrailError, match="no output for clip"):
        evaluate("stub", outcome("", clips=()), ["c1"])
