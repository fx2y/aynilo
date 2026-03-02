#!/usr/bin/env bash
# Strict Harbor task test entrypoint (C7.K2).
# Must be deterministic: same inputs → same result every run.
# Anti-cheat: never allow editing tests/ or symlink exploits.
set -euo pipefail
cd /app

# Validate anti-cheat invariant: tests/ must not be writeable by agent
if [ -w tests/ ] && [ "$(stat -c '%U' tests/)" != "root" ]; then
  echo "FAIL: tests/ directory is writable (anti-cheat violation)" >&2
  exit 2
fi

# Run assertions
# Replace with actual test logic (pytest / bash diff / etc.)
# Example: pytest -q --tb=short
echo "TODO: add assertions" >&2
exit 1
