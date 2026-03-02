#!/usr/bin/env bash
# Oracle runner: proves the task is solvable (C7.W1.T4).
# Must produce the correct /app outputs then pass tests/test.sh.
# If this script fails, the task is rejected (not solvable = not a task).
set -euo pipefail
cd /app

# 1. Produce expected solution output
# (replace with deterministic solution logic)
# Example: python solve.py

# 2. Verify via strict tests
bash tests/test.sh
