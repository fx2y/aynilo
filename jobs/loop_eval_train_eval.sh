#!/usr/bin/env bash
# jobs/loop_eval_train_eval.sh - Deterministic eval -> train -> eval loop wrapper (C4.W5.T2).
set -euo pipefail

ENV_NAME=""
CFG=""
MODEL=""
N=20
OUT_DIR="runs/loop"
DRY_RUN="false"

usage() {
    cat <<'EOF'
Usage: bash jobs/loop_eval_train_eval.sh --env ENV --cfg PATH --model MODEL [OPTIONS]
  --env ENV        Environment ID (required)
  --cfg PATH       Config TOML path (required)
  --model MODEL    Model ID or checkpoint path (required)
  --n N            Eval sample count (default: 20)
  --out-dir DIR    Output directory for digest/artifacts (default: runs/loop)
  --dry-run        Emit args_digest.txt and print commands without executing
  --help, -h       Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --env)     ENV_NAME="$2"; shift 2 ;;
        --cfg)     CFG="$2"; shift 2 ;;
        --model)   MODEL="$2"; shift 2 ;;
        --n)       N="$2"; shift 2 ;;
        --out-dir) OUT_DIR="$2"; shift 2 ;;
        --dry-run) DRY_RUN="true"; shift ;;
        --help|-h) usage; exit 0 ;;
        *)
            echo "ERROR: unknown arg: $1" >&2
            exit 2 ;;
    esac
done

if [[ -z "$ENV_NAME" ]]; then
    echo "ERROR: --env required" >&2
    exit 2
fi
if [[ -z "$CFG" ]]; then
    echo "ERROR: --cfg required" >&2
    exit 2
fi
if [[ -z "$MODEL" ]]; then
    echo "ERROR: --model required" >&2
    exit 2
fi
if [[ ! -f "$CFG" ]]; then
    echo "ERROR: config file not found: $CFG" >&2
    exit 1
fi

mkdir -p "$OUT_DIR"

ARGS_DIGEST="$(python3 -c '
import hashlib, json, pathlib, sys
env_name, cfg_path, model, n = sys.argv[1:5]
cfg_bytes = pathlib.Path(cfg_path).read_bytes()
payload = json.dumps(
    {"env": env_name, "model": model, "n": str(n), "cfg_sha": hashlib.sha256(cfg_bytes).hexdigest()},
    sort_keys=True,
).encode("utf-8")
print(hashlib.sha256(payload).hexdigest()[:16])
' "$ENV_NAME" "$CFG" "$MODEL" "$N")"

echo "${ARGS_DIGEST}" > "${OUT_DIR}/args_digest.txt"
echo "args_digest=${ARGS_DIGEST}"

EVAL_PRE=(uv run vf-eval "$ENV_NAME" --model "$MODEL" --n "$N" --cfg "$CFG")
TRAIN_CMD=(uv run rl --env "$ENV_NAME" --model "$MODEL" --cfg "$CFG")
EVAL_POST=(uv run vf-eval "$ENV_NAME" --model "$MODEL" --n "$N" --cfg "$CFG")

if [[ "$DRY_RUN" == "true" ]]; then
    echo "DRY_RUN [pre-eval]:  ${EVAL_PRE[*]}"
    echo "DRY_RUN [train]:     ${TRAIN_CMD[*]}"
    echo "DRY_RUN [post-eval]: ${EVAL_POST[*]}"
    echo "LOOP DONE (dry-run)"
    exit 0
fi

"${EVAL_PRE[@]}"
"${TRAIN_CMD[@]}"
"${EVAL_POST[@]}"
echo "LOOP DONE"
