#!/usr/bin/env bash
# jobs/flywheel_daily.sh - Daily failure-mining flywheel wrapper (C7.W8.T3).
set -euo pipefail

DATE="$(date +%F)"
STORE="runs/"
OUT_DIR="artifacts/flywheel_daily"
TOP=5
REGISTRY="registry.json"
DATASET="failure-tasks"
DRY_RUN="false"
GATE_AFTER_TRAIN="false"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --date)             DATE="$2"; shift 2 ;;
        --store)            STORE="$2"; shift 2 ;;
        --out-dir)          OUT_DIR="$2"; shift 2 ;;
        --top)              TOP="$2"; shift 2 ;;
        --registry)         REGISTRY="$2"; shift 2 ;;
        --dataset)          DATASET="$2"; shift 2 ;;
        --dry-run)          DRY_RUN="true"; shift ;;
        --gate-after-train) GATE_AFTER_TRAIN="true"; shift ;;
        --help|-h)
            echo "Usage: bash jobs/flywheel_daily.sh [--date YYYY-MM-DD] [--store DIR] [--out-dir DIR] [--top N] [--dry-run] [--gate-after-train]"
            exit 0 ;;
        *)
            echo "ERROR: unknown arg: $1" >&2
            exit 2 ;;
    esac
done

DAY_DIR="${OUT_DIR}/${DATE}"
mkdir -p "${DAY_DIR}"

echo "date=${DATE}"
echo "store=${STORE}"

MANIFEST="${DAY_DIR}/manifest.json"
DIGEST_FILE="${DAY_DIR}/manifest_digest.txt"

CMD=(
    uv run python -m tools.task_pr
    --from-traces "${STORE}"
    --registry "${REGISTRY}"
    --dataset "${DATASET}"
    --top "${TOP}"
    --out "${MANIFEST}"
)
if [[ "$DRY_RUN" == "true" ]]; then
    CMD+=(--dry-run)
fi

"${CMD[@]}"

if [[ -f "$MANIFEST" ]]; then
    DIGEST="$(python3 -c 'import hashlib, pathlib, sys; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())' "$MANIFEST")"
    cat > "$DIGEST_FILE" <<EOF
date=${DATE}
manifest_digest=${DIGEST}
EOF
    echo "manifest=${MANIFEST}"
    echo "manifest_digest=${DIGEST}"
fi

if [[ "$GATE_AFTER_TRAIN" == "true" ]]; then
    echo "gate_cmd=make gate-local NEW=eval_reports/<run>/pr.json BASE=ci/baseline_last_good.json OUT=${DAY_DIR}/gate_diff.json"
fi
