#!/usr/bin/env bash
# ops/otel/run-lgtm.sh — reproducible local LGTM (Loki+Grafana+Tempo+Mimir) stack.
# Zero bespoke infra: uses docker-otel-lgtm only.
# Usage: ./ops/otel/run-lgtm.sh [--pull]
set -euo pipefail

LGTM_DIR="${LGTM_DIR:-/tmp/docker-otel-lgtm}"
OTEL_COL_CFG="$(cd "$(dirname "$0")" && pwd)/otelcol.yaml"

# Clone or update docker-otel-lgtm
if [[ ! -d "$LGTM_DIR" ]]; then
  git clone --depth=1 https://github.com/grafana/docker-otel-lgtm "$LGTM_DIR"
else
  if [[ "${1:-}" == "--pull" ]]; then
    git -C "$LGTM_DIR" pull --ff-only
  fi
fi

# Export OTLP env for ops-ui
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_SERVICE_NAME=ops-ui

echo "==> Starting LGTM stack (Grafana on :3001, OTLP on :4318)"
echo "==> Grafana: http://localhost:3001  (admin/admin)"
echo "==> Ctrl+C to stop"

# Start with OTel collector config override if supported
if docker run --help 2>&1 | grep -q -- '--volume'; then
  docker run --rm -it \
    -p 3000:3000 -p 4317:4317 -p 4318:4318 \
    -v "$OTEL_COL_CFG:/otel-lgtm/otelcol-config.yaml:ro" \
    grafana/otel-lgtm:latest
else
  cd "$LGTM_DIR" && ./run-lgtm.sh
fi
