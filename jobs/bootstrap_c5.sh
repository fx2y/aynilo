#!/usr/bin/env bash
# jobs/bootstrap_c5.sh - Bootstrap C5 training workspace and validate rl.toml.
set -euo pipefail

DRY_RUN="false"
CFG="experiments/c5/rl.toml"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run) DRY_RUN="true"; shift ;;
        --cfg)     CFG="$2"; shift 2 ;;
        --help|-h)
            echo "Usage: bash jobs/bootstrap_c5.sh [--dry-run] [--cfg PATH]"
            exit 0 ;;
        *)
            echo "ERROR: unknown arg: $1" >&2
            exit 1 ;;
    esac
done

echo "[bootstrap_c5] syncing dependencies: uv sync --locked"
if [[ "$DRY_RUN" != "true" ]]; then
    uv sync --locked
fi

if [[ -n "${WANDB_API_KEY:-}" ]]; then
    echo "[bootstrap_c5] WANDB_API_KEY detected; authenticating wandb"
    if [[ "$DRY_RUN" != "true" ]]; then
        uv run wandb login "$WANDB_API_KEY"
    fi
else
    echo "[bootstrap_c5] WANDB_API_KEY not set; skipping wandb login"
fi

if [[ -n "${HF_TOKEN:-}" ]]; then
    echo "[bootstrap_c5] HF_TOKEN detected; authenticating Hugging Face"
    if [[ "$DRY_RUN" != "true" ]]; then
        uv run huggingface-cli login --token "$HF_TOKEN"
    fi
else
    echo "[bootstrap_c5] HF_TOKEN not set; skipping Hugging Face login"
fi

echo "[bootstrap_c5] validating config: ${CFG}"
if [[ ! -f "$CFG" ]]; then
    echo "ERROR: config not found: $CFG" >&2
    exit 1
fi

if [[ "$DRY_RUN" != "true" ]]; then
    uv run python -c "
import pathlib, tomllib
from experiments.config_validate import validate_rl_config
cfg = tomllib.loads(pathlib.Path('${CFG}').read_text())
validate_rl_config(cfg)
print('rl.toml OK:', cfg['orchestrator']['env']['id'])
"
else
    echo "DRY_RUN: validated ${CFG}"
fi
