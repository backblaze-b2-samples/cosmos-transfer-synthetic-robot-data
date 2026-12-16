"""The guardrail gate: decides whether a generation outcome may be labeled,
stored and published.

For Cosmos runs the run fails, before anything is written under `clips/` or the
manifest, when:
- the CLI exited non-zero (with `--no-keep-going`, a block raises);
- the log contains a "Guardrail blocked" line;
- the log contains a "Guardrail checks on ... are disabled" line;
- any clip's log section lacks either "Passed guardrail on prompt" or
  "Passed guardrail on generated video";
- any clip has no output file.
Stub runs have no model and no guardrails: they pass only on exit code 0 with
every output present, and their entries say `not-applicable-stub`.
The failure message says, per clip, which stage blocked or which pass line is
missing, so a reader knows whether to change the prompt or the seed.
"""

import re
from collections.abc import Mapping

from app.config.cosmos import (
    LOG_BLOCKED,
    LOG_BLOCKED_NEGATIVE,
    LOG_BLOCKED_PROMPT,
    LOG_BLOCKED_VIDEO,
    LOG_DISABLED_RE,
    LOG_PASS_PROMPT,
    LOG_PASS_VIDEO,
    LOG_SAMPLE_START,
)
from app.repo.generators import GenerationOutcome
from app.service.errors import GuardrailError

_DISABLED = re.compile(LOG_DISABLED_RE)


def split_by_clip(log_text: str, clip_ids: list[str]) -> dict[str, str]:
    """Log text per clip, from each "Processing sample <id>" line to the next."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in log_text.splitlines():
        if LOG_SAMPLE_START in line:
            words = line.split(LOG_SAMPLE_START, 1)[1].split()
            current = words[0] if words and words[0] in clip_ids else None
            if current:
                sections.setdefault(current, [])
        if current:
            sections[current].append(line)
    return {k: "\n".join(v) for k, v in sections.items()}


# (log marker, stage, when it blocked, what to change) in the order the generator checks.
_BLOCKS = (
    (LOG_BLOCKED_PROMPT, "prompt", "before generation", "the prompt"),
    (LOG_BLOCKED_NEGATIVE, "negative prompt", "before generation", "the negative prompt"),
    (LOG_BLOCKED_VIDEO, "video", "after generation", "the seed or prompt"),
)
_PROMPT_SHOWN = 40


def _clip_label(clip: str, variations: Mapping[str, tuple[int, str]] | None) -> str:
    """The clip id, plus its variation (seed and a short prompt) when known."""
    if not variations or clip not in variations:
        return f"clip {clip}"
    seed, prompt = variations[clip]
    shown = prompt if len(prompt) <= _PROMPT_SHOWN else prompt[:_PROMPT_SHOWN].rstrip() + "..."
    return f'clip {clip} (seed {seed}, prompt "{shown}")'


def _diagnose_clip(clip: str, text: str,
                   variations: Mapping[str, tuple[int, str]] | None) -> tuple[str | None, bool]:
    """One problem sentence for a clip, or None, and whether a block explains it."""
    label = _clip_label(clip, variations)
    if not text:
        return f"clip {clip} has no log section (it was not processed)", False
    for marker, stage, when, change in _BLOCKS:
        if marker in text:
            passed = " (its prompt passed)" if stage in ("video", "negative prompt") \
                and LOG_PASS_PROMPT in text else ""
            return (f"the {stage} guardrail blocked {label} {when}{passed}; change {change} "
                    "of that variation and start a new run"), True
    lacks = [name for name, line in (("prompt", LOG_PASS_PROMPT), ("video", LOG_PASS_VIDEO))
             if line not in text]
    if lacks:
        return f"{label} lacks the {' and '.join(lacks)} guardrail pass line" + (
            "s" if len(lacks) > 1 else ""), False
    return None, False


def evaluate(kind: str, outcome: GenerationOutcome, clip_ids: list[str],
             variations: Mapping[str, tuple[int, str]] | None = None) -> str:
    """Return the entries' guardrail status, or raise GuardrailError.

    `variations` maps a clip id to its (seed, prompt), only to make the message
    say which variation a clip is.
    """
    problems: list[str] = []
    if outcome.exit_code != 0:
        problems.append(f"generator exited with code {outcome.exit_code}")

    if kind == "stub":
        missing = [c for c in clip_ids if c not in outcome.outputs]
        if missing:
            problems.append(f"no output for clip(s): {', '.join(missing)}")
        if problems:
            raise GuardrailError("; ".join(problems))
        return "not-applicable-stub"

    log = outcome.log_text
    sections = split_by_clip(log, clip_ids)
    blocked: set[str] = set()
    clip_problems: list[str] = []
    for clip in clip_ids:
        problem, is_block = _diagnose_clip(clip, sections.get(clip, ""), variations)
        if problem:
            clip_problems.append(problem)
        if is_block:
            blocked.add(clip)
    # A blocked clip has no output because of the block; do not repeat it.
    missing = [c for c in clip_ids if c not in outcome.outputs and c not in blocked]
    if missing:
        problems.append(f"no output for clip(s): {', '.join(missing)}")
    if LOG_BLOCKED in log and not blocked:
        problems.append("a guardrail blocked generation")
    if _DISABLED.search(log):
        problems.append("the log reports disabled guardrail checks")
    problems.extend(clip_problems)
    if problems:
        raise GuardrailError("guardrail gate failed: " + "; ".join(problems))
    return "passed"
