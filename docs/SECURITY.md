<!-- last_verified: 2026-12-15 -->
# Security

Security principles and implementation for cosmos-transfer-synthetic-robot-data.

## Trust Boundaries

- **Frontend -> API**: CORS-restricted to configured origins, scoped to `GET/POST/DELETE/OPTIONS`. `allow_credentials` is `False` (no cookie/session auth); enable it only alongside real auth and a tightened origin allowlist.
- **API -> B2**: authenticated via `B2_APPLICATION_KEY_ID` + `B2_APPLICATION_KEY`, signature v4, S3-compatible API only. One boto3 client, user agent `b2ai-cosmos-synthetic-data-releases`, endpoint derived from `B2_REGION`.
- **Client -> B2**: presigned GET URLs only, 10-minute expiry: `inline` for video playback and previews, `attachment` for downloads. The browser never writes to B2 and the bucket stays private.
- **API -> Cosmos subprocess**: same host; it reads only files the API wrote (spec JSONs, staged clips, controls) and its environment has `COSMOS_SMOKE` removed and `HF_HUB_OFFLINE=1` and `UV_OFFLINE=1` set.

## Guardrails Cannot Be Disabled

The NVIDIA Open Model License that covers the Cosmos weights terminates the user's rights if its safety guardrails are bypassed or disabled. The sample enforces that in code, not by convention:

- No setting, endpoint, form field or CLI flag turns guardrails off.
- `COSMOS_SMOKE` disables guardrails upstream (`cosmos_transfer2/config.py`: `disable_guardrails = True if SMOKE`). Preflight refuses any run while it is set in the API environment, and the child process never receives it. The API refuses to start while it is set, and so does the `pnpm data` CLI (`services/api/scripts/cosmos_data.py`). Neither unsets it silently: the operator must remove it and restart.
- Every generation passes `--no-keep-going`, so a guardrail block raises and the CLI exits non-zero instead of skipping the clip.
- The guardrail gate (`app/service/guardrail.py`) fails the run when the exit code is non-zero, the log contains "Guardrail blocked" or "Guardrail checks on ... are disabled", or any clip lacks "Passed guardrail on prompt" or "Passed guardrail on generated video". The error says, per clip, which guardrail blocked it or which pass line is missing. A failed gate writes nothing under `clips/` and nothing to the manifest; the run cannot be published.
- `GET /model` always reports `guardrails_enabled: true`.

## Gated Weights and HF_TOKEN

- Three NVIDIA repos (`Cosmos-Transfer2.5-2B`, `Cosmos-Predict2.5-2B`, `Cosmos-Guardrail1`) are gated on Hugging Face. `HF_TOKEN` must belong to an account that accepted their terms in a browser; a valid token alone returns 403.
- `HF_TOKEN` is needed only once, by `infra/gpu-vm/setup_cosmos.sh`, to download the pinned snapshots. Generation runs with `HF_HUB_OFFLINE=1` and `UV_OFFLINE=1` and never contacts Hugging Face or PyPI.
- Upstream loads `Qwen3Guard-Gen-0.6B`, `siglip-so400m-patch14-384` and `siglip2-so400m-patch16-naflex` without a revision. The setup script downloads them at fixed commits and points the cache's `refs/main` at those commits; preflight refuses a run when any of them drifts. Nothing unpinned can be loaded.

## Authentication & Multi-Tenancy

- **No auth by design.** Every route is unauthenticated: any client that reaches the API can list captures, start GPU runs, publish releases, and browse, download or delete bucket objects outside the protected prefixes. Run it on localhost or behind an SSH tunnel (see [infra/gpu-vm/README.md](../infra/gpu-vm/README.md)); never expose a GPU host's ports publicly.
- **Adding auth to a clone does not close this automatically.** You must require auth on every route AND scope listings and reads to the caller's own prefixes.

## Release Immutability

- No endpoint or CLI command edits or deletes a release. Publishing refuses when the target `v<N>/` prefix already has objects, and writes `_SUCCESS.json` last so a half-written release is never listed as published.
- The bucket explorer refuses `DELETE` (409) for keys under `<DATA_PREFIX>synthetic/` and `<DATA_PREFIX>releases/`, so one click in the explorer cannot break a run's lineage or a release.
- These are application-level guarantees: anyone holding a key with `deleteFiles` can still remove objects directly. For a hard guarantee, enable [Object Lock](https://www.backblaze.com/docs/cloud-storage-object-lock) on the bucket and apply a retention period to release objects. Configuring it is out of scope for this sample.

## Rate Limiting

- Per-IP fixed-window limiter (`app/runtime/ratelimit.py`), configurable via `RATE_LIMIT_PER_MINUTE` (reads) and `RATE_LIMIT_WRITE_PER_MINUTE` (runs, publishes, deletes, downloads, previews). Guards against DoS and transaction/egress cost amplification on the unauthenticated endpoints.
- In-process, per replica: see [RELIABILITY.md](RELIABILITY.md).

## Input Validation

- Robot, session and dataset names match `^[a-z0-9][a-z0-9-]{0,62}$`; run and clip ids match `<YYYYMMDDTHHMMSSZ>-<8 hex>`, so neither can inject path segments into keys.
- Run sources must be `.mp4` captures of the requested robot and session; 1 to 8 sources, 1 to 4 variations, prompts up to 4,000 characters, seeds 0 to 2^31-1.
- Captures are staged only when their bytes match the SHA-256 recorded at seed time.
- Explorer keys: empty keys and path traversal patterns (`../`, `%2e%2e`, backslashes, null bytes) rejected; optional `ALLOWED_KEY_PREFIX` confinement.

## Response Hardening

- Baseline headers on every API response: `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`
- Interactive API docs can be disabled with `ENABLE_DOCS=false`

## CI Permissions

- `.github/workflows/ci.yml` sets `permissions: contents: read` at the workflow level, so `GITHUB_TOKEN` is read-only in every job. Widen per job, never at the top level.

## Secrets Management

- All secrets loaded via environment variables (pydantic-settings); never committed; `.env.example` documents names without values.
- Use a B2 application key scoped to one bucket (see [setup-b2.md](setup-b2.md)). Never make the bucket public: playback uses presigned URLs.

## Dependency and Secret Detection

- [`.github/dependabot.yml`](../.github/dependabot.yml) opens weekly update PRs for the pnpm workspace and `services/api` Python dependencies.
- [`.pre-commit-config.yaml`](../.pre-commit-config.yaml) runs a pinned `detect-secrets` hook against staged changes.
- GitHub secret scanning and push protection are provider-level settings that an administrator must enable; do not represent them as enabled until confirmed.

## Agent Security Rules

- Never commit `.env`, credentials, or API keys
- Never print them either: the canonical rule lives in
  [AGENTS.md §12: Secret Handling](../AGENTS.md#12-secret-handling) (agents
  read AGENTS.md first); don't restate it here, it only drifts. The link is
  anchored and `pnpm check:agent-docs` verifies that it still resolves.
- The user request and trusted repository instructions are authoritative; see
  [AGENTS.md: Instruction Authority](../AGENTS.md#instruction-authority).
- Never weaken validation, the guardrail gate or the release guards without explicit instruction
- Never bypass CORS, auth, or input sanitization
- Always validate at system boundaries
