#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/apps/ops-ui/.env.live"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
fi

: "${C6_LIVE_RUNS_API:?missing C6_LIVE_RUNS_API (or apps/ops-ui/.env.live)}"
: "${C6_LIVE_RUNS_API_TOKEN:?missing C6_LIVE_RUNS_API_TOKEN (or apps/ops-ui/.env.live)}"
: "${C6_LIVE_RUN_ID:?missing C6_LIVE_RUN_ID (or apps/ops-ui/.env.live)}"
: "${C6_LIVE_TRACE_ID:?missing C6_LIVE_TRACE_ID (or apps/ops-ui/.env.live)}"
: "${C6_LIVE_BASE_RUN_ID:?missing C6_LIVE_BASE_RUN_ID (or apps/ops-ui/.env.live)}"
: "${C6_LIVE_CAND_RUN_ID:?missing C6_LIVE_CAND_RUN_ID (or apps/ops-ui/.env.live)}"

cd "$ROOT"

echo "[c6-live-gate] step=preflight"
uv run python tools/c6_live_preflight.py

echo "[c6-live-gate] step=e2e-live"
cd apps/ops-ui
pnpm test:e2e:live

echo "[c6-live-gate] PASS all checks"
