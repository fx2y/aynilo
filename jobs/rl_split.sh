#!/usr/bin/env bash
# jobs/rl_split.sh - Split trainer/inference/orchestrator launch wrapper with shared cfg_digest.
set -euo pipefail

CFG="experiments/c5/rl.toml"
DRY_RUN="false"
OVERRIDES=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --cfg)      CFG="$2"; shift 2 ;;
        --override) OVERRIDES+=("$2"); shift 2 ;;
        --dry-run)  DRY_RUN="true"; shift ;;
        --help|-h)
            echo "Usage: bash jobs/rl_split.sh [--cfg PATH] [--override PATH]... [--dry-run]"
            exit 0 ;;
        *)
            echo "ERROR: unknown arg: $1" >&2
            exit 1 ;;
    esac
done

if [[ ! -f "$CFG" ]]; then
    echo "ERROR: config not found: $CFG" >&2
    exit 1
fi

for ov in "${OVERRIDES[@]+"${OVERRIDES[@]}"}"; do
    if [[ ! -f "$ov" ]]; then
        echo "ERROR: override not found: $ov" >&2
        exit 1
    fi
done

CFG_DIGEST="$(python3 -c '
import hashlib, pathlib, sys
h = hashlib.sha256()
for p in sys.argv[1:]:
    h.update(pathlib.Path(p).read_bytes())
    h.update(b"\n---\n")
print(h.hexdigest())
' "$CFG" "${OVERRIDES[@]+"${OVERRIDES[@]}"}")"

echo "cfg_digest=${CFG_DIGEST}"

EXTRA=()
for ov in "${OVERRIDES[@]+"${OVERRIDES[@]}"}"; do
    EXTRA+=(@ "$ov")
done

TRAINER_CMD=(uv run trainer @ "$CFG" "${EXTRA[@]+"${EXTRA[@]}"}")
INFER_CMD=(uv run inference @ "$CFG" "${EXTRA[@]+"${EXTRA[@]}"}")
ORCH_CMD=(uv run orchestrator @ "$CFG" "${EXTRA[@]+"${EXTRA[@]}"}")

if [[ "$DRY_RUN" == "true" ]]; then
    echo "DRY_RUN: ${TRAINER_CMD[*]}"
    echo "DRY_RUN: ${INFER_CMD[*]}"
    echo "DRY_RUN: ${ORCH_CMD[*]}"
    exit 0
fi

echo "Run these three processes in separate terminals:"
echo "  ${TRAINER_CMD[*]}"
echo "  ${INFER_CMD[*]}"
echo "  ${ORCH_CMD[*]}"
