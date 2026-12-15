# Product

## Users

Robotics and ML engineers who expand a small set of real robot captures into
training data with an open video model on one GPU, and the AI coding agents
working on their behalf. Their context: synthetic variations are only useful if
each one can be traced back to the capture, control, prompt, seed and exact
model behind it, and if a dataset cannot change after a team trains on it.

## Product Purpose

Stage real robot clips from Backblaze B2 with verified checksums, derive Canny
edge controls, generate fixed-seed variations with NVIDIA Cosmos-Transfer2.5-2B
with every guardrail on, label each clip as synthetic in the file and in a
lineage manifest, and publish immutable, versioned releases with a SHA-256 for
every object. Success = an engineer can take any clip from a release and, from
B2 alone, find its source capture, its control, its settings and its model
revision, and prove the release has not changed.

## Maturity and Support Boundary

This is a maintained open-source sample, not a hosted product. It is built with
production-minded controls, but adopters own validation, security, deployment
and operations for their use. Repository defects and feature requests go
through the public GitHub issue tracker; B2 account, billing, service and API
questions go through Backblaze Support. The sample is not covered by the
Backblaze service level agreement, and no SLA is provided for the repository
software. The model weights are covered by their own licenses, not by this
repository's license.

## Brand Personality

Precise, sober, auditable. The interface reads like an engineering tool for a
data pipeline: statuses, checksums, revisions and lineage are shown plainly,
never hidden behind marketing copy.

## Anti-references

- **Black-box generation.** No clip without its inputs, settings and model
  revision one click away.
- **Silent safety.** Guardrails are never optional, and a block is shown as a
  failed run with its log, not swallowed.
- **Generic AI/SaaS slop.** No gradient text, hero metrics, decorative motion or
  glassmorphism.

## Design Principles

- **Lineage first.** Every screen that shows a synthetic clip shows where it came
  from: source, control, prompt, seed, model, license.
- **Immutable means immutable.** Releases have list, detail and verify; no edit,
  no delete.
- **Honest about the hardware.** Without a CUDA GPU the stub generator says so
  everywhere it matters.
- **Every state is designed.** Loading, empty, error and long-running states are
  explicit; active runs poll and say which stage they are in.

## Accessibility & Inclusion

Target **WCAG 2.1 AA**. Body text ≥ 4.5:1, large/bold text ≥ 3:1, visible focus
indicators, full keyboard navigation, labelled form controls and video players,
and a `prefers-reduced-motion` alternative for every animation. Full light and
dark theme parity.
