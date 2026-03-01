#!/usr/bin/env bash
# ci/run_eval.sh - Run vf-eval on sentinel set; write structured report.
#
# Usage: ./ci/run_eval.sh [OPTIONS]
#   --model MODEL           Checkpoint model path or HF repo (required)
#   --base-url URL          Inference server base URL
#   --n N                   Number of eval samples (default: 20)
#   --max-tokens N          Max tokens per episode (default: 512)
#   --run-id RUN_ID         Run identifier (default: timestamp)
#   --step STEP             Checkpoint step label (default: latest)
#   --baseline PATH         Baseline report for gate comparison (optional)
#   --reports-dir DIR       Report root directory (default: eval_reports)
#   --dry-run               Print commands; emit deterministic stub report JSON
#
# Report path convention: eval_reports/<run_id>/<step>.json  (C5.W4.T2)
# Diff   path convention: eval_reports/<run_id>/<step>_diff.json

set -euo pipefail

MODEL=""
BASE_URL=""
N=20
MAX_TOKENS=512
RUN_ID=""
STEP="latest"
BASELINE=""
REPORTS_DIR="eval_reports"
DRY_RUN="false"

write_dry_run_report() {
    local report_path="$1"
    local model="$2"
    cat > "$report_path" <<EOF
{
  "advantage_ratio": -1.0,
  "config_hash": "",
  "cost_usd": 0.0,
  "env_hash": "",
  "latency_s": 0.0,
  "model": "$model",
  "rollout_count": 0,
  "score": 0.0,
  "score_per_dollar": 0.0,
  "score_per_sec": 0.0,
  "ts": "1970-01-01T00:00:00+00:00"
}
EOF
}

# Parse args
while [[ $# -gt 0 ]]; do
    case "$1" in
        --model)        MODEL="$2";       shift 2 ;;
        --base-url)     BASE_URL="$2";    shift 2 ;;
        --n)            N="$2";           shift 2 ;;
        --max-tokens)   MAX_TOKENS="$2";  shift 2 ;;
        --run-id)       RUN_ID="$2";      shift 2 ;;
        --step)         STEP="$2";        shift 2 ;;
        --baseline)     BASELINE="$2";    shift 2 ;;
        --reports-dir)  REPORTS_DIR="$2"; shift 2 ;;
        --dry-run)      DRY_RUN="true";   shift ;;
        --help|-h)
            grep '^#' "$0" | head -20 | sed 's/^# //'
            exit 0 ;;
        *)
            echo "Unknown arg: $1" >&2
            exit 2 ;;
    esac
done

if [[ -z "$MODEL" ]]; then
    echo "ERROR: --model is required" >&2
    exit 2
fi

# Default run_id to UTC timestamp
if [[ -z "$RUN_ID" ]]; then
    RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
fi

# Resolve report paths (C5.W4.T2 convention)
REPORT_PATH="${REPORTS_DIR}/${RUN_ID}/${STEP}.json"
DIFF_PATH="${REPORTS_DIR}/${RUN_ID}/${STEP}_diff.json"

# Always create the report directory (even in dry-run, for path verification)
mkdir -p "$(dirname "$REPORT_PATH")"

echo "REPORT_PATH=${REPORT_PATH}"
echo "DIFF_PATH=${DIFF_PATH}"

# Build eval command
EVAL_CMD=(uv run vf-eval "$MODEL" --n "$N" --max-tokens "$MAX_TOKENS" --out "$REPORT_PATH")
if [[ -n "$BASE_URL" ]]; then
    EVAL_CMD+=(--base-url "$BASE_URL")
fi

if [[ "$DRY_RUN" == "true" ]]; then
    echo "DRY RUN: ${EVAL_CMD[*]}"
    write_dry_run_report "$REPORT_PATH" "$MODEL"
    echo "DRY_RUN_REPORT_WRITTEN=${REPORT_PATH}"
else
    "${EVAL_CMD[@]}"
fi

# Gate against baseline if provided
if [[ -n "$BASELINE" && -f "$BASELINE" ]]; then
    GATE_CMD=(uv run python tools/metric_gate.py "$REPORT_PATH" "$BASELINE" --out "$DIFF_PATH")
    if [[ "$DRY_RUN" == "true" ]]; then
        echo "DRY RUN: ${GATE_CMD[*]}"
    else
        "${GATE_CMD[@]}"
    fi
fi
