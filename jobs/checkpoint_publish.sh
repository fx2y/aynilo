#!/usr/bin/env bash
# jobs/checkpoint_publish.sh - Discover top-level checkpoint files and optionally publish to HF (C5.W4.T4).
set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: bash jobs/checkpoint_publish.sh <checkpoint_dir> [hf_repo]" >&2
    exit 2
fi

CKPT_DIR="$1"
HF_REPO="${2:-}"

if [[ ! -d "$CKPT_DIR" ]]; then
    echo "ERROR: checkpoint directory not found: $CKPT_DIR" >&2
    exit 1
fi

FILES=()
while IFS= read -r f; do
    [[ -n "$f" ]] && FILES+=("$f")
done < <(
    find "$CKPT_DIR" -maxdepth 1 -type f \( -name '*.pt' -o -name '*.safetensors' -o -name 'config.json' \) | sort
)

if [[ ${#FILES[@]} -eq 0 ]]; then
    echo "ERROR: no checkpoint files found in $CKPT_DIR" >&2
    exit 1
fi

echo "Discovered ${#FILES[@]} checkpoint file(s) in $CKPT_DIR:"
for f in "${FILES[@]}"; do
    echo "  - $(basename "$f")"
done

if [[ -z "$HF_REPO" ]]; then
    echo "DRY RUN: no hf_repo specified; skipping publish"
    exit 0
fi

uv run huggingface-cli upload "$HF_REPO" "$CKPT_DIR"
