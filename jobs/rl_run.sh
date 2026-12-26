#!/usr/bin/env bash
# jobs/rl_run.sh - Single-process prime-rl launch wrapper with deterministic cfg/export digests.
set -euo pipefail

CFG="experiments/c5/rl.toml"
DRY_RUN="false"
EXPORT_MANIFEST=""
OVERRIDES=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --cfg)             CFG="$2"; shift 2 ;;
        --override)        OVERRIDES+=("$2"); shift 2 ;;
        --export-manifest) EXPORT_MANIFEST="$2"; shift 2 ;;
        --dry-run)         DRY_RUN="true"; shift ;;
        --help|-h)
            echo "Usage: bash jobs/rl_run.sh [--cfg PATH] [--override PATH]... [--export-manifest PATH] [--dry-run]"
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

if [[ -n "$EXPORT_MANIFEST" ]]; then
    if [[ ! -f "$EXPORT_MANIFEST" ]]; then
        echo "ERROR: export manifest not found: $EXPORT_MANIFEST" >&2
        exit 1
    fi
    python3 -c '
import hashlib, json, pathlib, sys
p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
digest = hashlib.sha256(raw).hexdigest()
data = json.loads(raw.decode("utf-8"))
shards = data.get("shards", [])
print(f"export_manifest={p}")
print(f"export_digest={digest}")
print(f"export_shards={len(shards)}")
env_id = data.get("env_id")
if env_id:
    print(f"export_env_id={env_id}")
' "$EXPORT_MANIFEST"
fi

CMD=(uv run rl @ "$CFG")
for ov in "${OVERRIDES[@]+"${OVERRIDES[@]}"}"; do
    CMD+=(@ "$ov")
done

if [[ "$DRY_RUN" == "true" ]]; then
    echo "DRY_RUN: ${CMD[*]}"
    exit 0
fi

exec "${CMD[@]}"
