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
"""

import re

from app.config.cosmos import (
    LOG_BLOCKED,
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


def evaluate(kind: str, outcome: GenerationOutcome, clip_ids: list[str]) -> str:
    """Return the entries' guardrail status, or raise GuardrailError."""
    problems: list[str] = []
    if outcome.exit_code != 0:
        problems.append(f"generator exited with code {outcome.exit_code}")
    missing = [c for c in clip_ids if c not in outcome.outputs]
    if missing:
        problems.append(f"no output for clip(s): {', '.join(missing)}")

    if kind == "stub":
        if problems:
            raise GuardrailError("; ".join(problems))
        return "not-applicable-stub"

    log = outcome.log_text
    if LOG_BLOCKED in log:
        problems.append("a guardrail blocked generation")
    if _DISABLED.search(log):
        problems.append("the log reports disabled guardrail checks")
    sections = split_by_clip(log, clip_ids)
    for clip in clip_ids:
        text = sections.get(clip, "")
        if LOG_PASS_PROMPT not in text or LOG_PASS_VIDEO not in text:
            problems.append(f"clip {clip} lacks the prompt and video guardrail pass lines")
    if problems:
        raise GuardrailError("guardrail gate failed: " + "; ".join(problems))
    return "passed"
