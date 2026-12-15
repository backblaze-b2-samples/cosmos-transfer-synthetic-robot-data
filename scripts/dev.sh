#!/bin/sh
# Pick a free API port (uvicorn won't auto-pick), wire CORS + the
# web-side API URL to whatever we landed on, then hand off to
# concurrently. Next.js handles its own port fallback natively.
set -e

HERE="$(dirname "$0")"
API_PORT="$(node "$HERE/pick-port.mjs" 8000)"

if [ "$API_PORT" != "8000" ]; then
  printf '\n⚠  API on http://localhost:%s (8000 was busy)\n\n' "$API_PORT"
fi

export API_PORT
export NEXT_PUBLIC_API_URL="http://localhost:$API_PORT"
# Dev-only network policy (never set in prod): web bound to 127.0.0.1 and API
# CORS limited to localhost/127.0.0.1 unless DEV_ALLOW_PRIVATE_NETWORK=1 opts in
# to private-network origins. Exports WEB_HOST, API_CORS_ORIGIN_REGEX and
# DEV_ALLOW_PRIVATE_NETWORK (read by apps/web/next.config.ts).
eval "$(node "$HERE/dev-network.mjs")"
if [ "$DEV_ALLOW_PRIVATE_NETWORK" = "1" ]; then
  printf '\nDEV_ALLOW_PRIVATE_NETWORK=1: dev servers accept private-network origins\n\n'
fi

exec pnpm exec concurrently \
  --kill-others-on-fail \
  --names web,api \
  --prefix-colors blue,green \
  "pnpm dev:web" "pnpm dev:api"
