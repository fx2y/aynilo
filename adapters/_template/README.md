# _template adapter

Starter tree for converting an external benchmark into Terminal-Bench task dirs.

## Usage

```bash
# 1. Copy this tree
cp -r adapters/_template adapters/mybench

# 2. Implement build_tasks() in adapters/mybench/adapter.py

# 3. Run adapter
python -m adapters.mybench.run_adapter --src /data/mybench --out ./tasks/mybench

# 4. Gate: oracle must pass 100%
tb run --dataset-path ./tasks/mybench --agent oracle

# 5. Record parity baseline
python -m adapters.mybench.parity --tasks ./tasks/mybench --out adapters/mybench/parity.json
```

## Output layout

```
tasks/mybench/
  task_001/
    Dockerfile
    docker-compose.yaml
    task.yaml
    tests/
    solution.sh        # optional oracle
    run-tests.sh       # optional (falls back to pytest)
```

## parity_experiment.json

Machine-written by `parity.py`. Tracks resolved rate ± std across seeded runs.
Commit this file. Drift is reviewable in PR diffs.
