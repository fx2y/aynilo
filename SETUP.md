# Environment Setup Guide

## Prerequisites
- Python 3.12+
- Git 2.50+
- Docker 28+ (for task building/testing)
- uv 0.10+

## Quick Start

```bash
# Clone and enter repo
git clone <repo>
cd aynilo

# Sync Python dependencies
uv sync --locked

# Install pre-commit hooks (auto-runs gen-schema + gen-examples on commit)
pre-commit install

# Create local artifact/run directories (git-ignored)
mkdir -p runs/ artifacts/

# Run full CI gate (fmt lint type test)
make ci
```

## What Gets Set Up

- **Python env**: Pydantic, pytest, mypy, ruff via uv lockfile
- **Pre-commit hooks**: ruff format/lint, uv-lock, gen-schema, gen-examples
- **Run directories**: runs/ (Harbor execution traces), artifacts/ (test outputs)
- **Git ignored**: .venv/, runs/, artifacts/, spec-0/*.sqlite

## Key Workflows

### Making changes
```bash
# Edit code, commit
git add .
git commit -m "msg"
# Pre-commit hooks auto-run: ruff fmt/check, gen-schema, gen-examples
```

### Running tests
```bash
make ci          # Full gate: fmt lint type test
uv run pytest    # Tests only (304 passed, 3 skipped)
uv run mypy --strict contracts runtime harness adapters judge
uv run ruff check .
```

### Regenerating schemas/examples
```bash
uv run python scripts/gen_schema.py
uv run python scripts/gen_examples.py
# Or let pre-commit handle it on next commit
```

## LLM Judge Task Setup

If testing LLM judge flows, tasks need a sentinel JSONL file:

```bash
mkdir -p my_task/sentinels
echo '{"task_id":"t1","score":1.0}' > my_task/sentinels/v1.jsonl

# Task YAML with LLM judge
cat > my_task/task.yaml << 'YAML'
judge:
  type: llm
  waiver: "reason why deterministic impossible"
  sentinel_set: sentinels/v1.jsonl
YAML
```

## C5 Training (prime-rl)

```bash
# Bootstrap workspace (installs deps, optional wandb/hf auth, validates rl.toml)
bash jobs/bootstrap_c5.sh

# Training config: experiments/c5/rl.toml (single SSOT for all knobs)
# Validate env id policy before launching RL job:
uv run python -c "
import tomllib, pathlib
from experiments.config_validate import validate_rl_config
cfg = tomllib.loads(pathlib.Path('experiments/c5/rl.toml').read_text())
validate_rl_config(cfg)
print('env id OK:', cfg['orchestrator']['env']['id'])
"
```

See `docs/runbook_c5.md` for full training, eval, gate, and scale procedures.



For integration tests with actual Harbor runs:
- Install `harbor` and `tb` CLIs on PATH
- Tests build argv only (no execution) if CLI unavailable

## Troubleshooting

- **Lint fails on commit**: `uv run ruff check --fix . && uv run ruff format .`
- **Schema drift**: `make gen` or let pre-commit auto-gen on next commit
- **Modal auth needed**: Modal tests skip gracefully without ~/.modal.toml

