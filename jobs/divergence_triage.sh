#!/usr/bin/env bash
# jobs/divergence_triage.sh - Emit conservative override TOML for divergence triage (C5.W5.T5).
set -euo pipefail

EXP_DIR="experiments/c5"
DRY_RUN="false"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run) DRY_RUN="true"; shift ;;
        --help|-h)
            echo "Usage: bash jobs/divergence_triage.sh [EXP_DIR] [--dry-run]"
            exit 0 ;;
        -*)
            echo "ERROR: unknown arg: $1" >&2
            exit 1 ;;
        *)
            EXP_DIR="$1"
            shift ;;
    esac
done

OUT_FILE="${EXP_DIR}/overrides/divergence.toml"

if [[ "$DRY_RUN" == "true" ]]; then
    echo "DRY RUN: would write ${OUT_FILE}"
    exit 0
fi

mkdir -p "${EXP_DIR}/overrides"
cat > "${OUT_FILE}" <<'TOML'
# Emergency divergence triage overrides (conservative hyperparams)
[orchestrator]
max_tokens = 128

[training]
lr = 5e-7
clip_ratio = 0.3

[judge]
disable_llm = true
TOML

echo "Wrote ${OUT_FILE}"
