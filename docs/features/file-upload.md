# File Upload (not in this sample)

This sample has no browser upload. Real robot captures enter Backblaze B2 only
through the CLI (`pnpm data seed-capture`, `pnpm fixtures:fetch`), which records
each clip's SHA-256, source and license as object metadata; synthetic data
enters only through the generation pipeline. See
[Capture Staging](capture-staging.md) and [Guarded Generation](generation.md).

This page remains because the starter kit's frozen deployment runbook
(`infra/vercel/README.md`) links to it.
