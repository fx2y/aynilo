# aynilo

Deterministic agent evaluation and rollout kernel with content-addressed Pydantic contracts, a Modal-first sandbox execution ABI, deterministic and opt-in LLM judge pipelines, failure-mining automation, and a read-only Ops UI.

## Architecture

`aynilo` is designed as an embedded RLFT and evaluation substrate with strict layer boundaries and three `@runtime_checkable` extension seams: `SandboxProvider`, `DatasetAdapter`, and `JudgeAdapter`.

```text
contracts/    Pure Pydantic v2 schemas + BLAKE3/SHA-256 content-addressed IDs (zero infra deps)
runtime/      Provider-agnostic sandbox orchestrator (Modal cloud + Docker/Podman local parity)
harness/      Harbor subprocess boundary, TaskSet expansion, RunStore layout, trace normalization
judge/        Deterministic-first scoring, strict opt-in LLM judge with sentinel drift gating
envs/         Immutable CAS rollout store (JSONL shards), manifests, and RL env bridge
adapters/     Dataset adapters with explicit parity verification
tools/        Metric regression gate, failure mining, task minimization, scaffold/check, auto-PR
apps/ops-ui/  Next.js 15 / React 19 read-only CAS trace viewer with virtualization & OTLP links
```

### Core Capabilities

- **Content-Addressed Contracts (`contracts/`, `schemas/`, `examples/`)**
  - Frozen Pydantic v2 models (`extra="forbid"`, `frozen=True`) compute canonical JSON digests via BLAKE3/SHA-256 inside post-coercion validators.
  - Committed JSON Schema and golden example snapshots are verified in CI (`make gen-check`).
- **Modal-First `SandboxProvider` ABI (`runtime/`)**
  - Separates sandbox lifecycle (`SandboxHandle`) from process execution (`ProcessHandle`), drains `stdout`/`stderr` concurrently via `anyio` task groups to prevent pipe deadlocks, drops host `os.environ` in favor of explicit allowlists, and extracts path-hardened SHA-256 artifact blobs.
  - Provides `ModalProvider` for remote cloud sandboxes and `LocalProvider` (Docker/Podman with PID 1 isolation) verified by trace parity tests.
- **Deterministic + Opt-In LLM Judge (`judge/`)**
  - Separates infrastructure `RunStatus` from logical `JudgeVerdict` (`ENV_ERROR` > `TIMEOUT` > `TEST_FAIL` > `PASS`).
  - Deterministic test execution (`run-tests.sh` / `pytest`) is the default. Opting into an LLM judge requires an explicit `waiver` and `sentinel_set` in `task.yaml`, strict JSON verdict parsing (no prose fallbacks), median-of-N aggregation, sentinel drift calibration (`pstdev` + Pearson correlation), and decoupled reward/metric bundles.
- **Deterministic Eval Gates & Immutable Rollouts (`envs/`, `tools/metric_gate.py`, `ci/`)**
  - Append-only JSONL rollout shards and manifests pinned by SHA-256 (`{cfg_sha, dataset_sha, env_sha, shards}`).
  - Economics-aware checkpoint gating checks score regressions alongside cost and latency multipliers (`make gate-local`) with a single CI/local gate path.
- **Failure Mining, Minimization & Auto-PR Flywheel (`tools/`, `jobs/flywheel_daily.sh`)**
  - Ingests failing `trace.jsonl` runs, clusters failures by deterministic signature, minimizes failing tasks via delta deletion, scaffolds Harbor-canonical tasks (`tools/task_new.py`), verifies oracle solvability and flake/anti-cheat bounds (`tools/task_check.py`), registers datasets (`tools/dataset_add.py`), and builds reproducible auto-PR plans (`tools/task_pr.py`).
- **Expert Ops UI (`apps/ops-ui/`)**
  - Read-only Next.js 15 / React 19 trace viewer backed by Zod-validated Route Handlers (`app/api/*`), `@tanstack/react-virtual` list virtualization, keyboard navigation (`j`/`k`, `/`, `y`, `g+*`), URL deep-links, and optional OTLP/Grafana integration (`ops/otel/run-lgtm.sh`).

## Quick Start

### Prerequisites

- Python 3.12 (`uv` 0.10+)
- Node.js 20+ and `pnpm` (for `apps/ops-ui`)
- Docker or Podman (optional, for local live sandbox tests)

### Install and Run Quality Gates

```bash
git clone https://github.com/fx2y/aynilo.git
cd aynilo

# Sync Python dependencies from uv.lock
uv sync --locked

# Run formatting, lint, strict mypy, and pytest
make ci

# Run deterministic regression gate locally
bash ci/run_eval.sh --model dummy --run-id demo --step pr --dry-run
make gate-local NEW=eval_reports/demo/pr.json BASE=ci/baseline_last_good.json

# Run C7 flywheel aggregate gate
make c7-gate
```

### Ops UI Verification

```bash
cd apps/ops-ui
pnpm install
pnpm exec playwright install --with-deps chromium
cd ../..

# Runs Vitest unit/perf checks, TypeScript typecheck, and headless Playwright E2E
make c6-gate
```

### Regenerating Schemas and Examples

Whenever models in `contracts/` change, regenerate committed snapshots:

```bash
make gen
make gen-check
```

## Documentation

- [SETUP.md](./SETUP.md) — Local environment setup, pre-commit hooks, and troubleshooting
- [docs/adr/001-aynilo-architecture-and-execution-substrate.md](./docs/adr/001-aynilo-architecture-and-execution-substrate.md) — Execution substrate and content-addressed contracts
- [docs/adr/002-harness-and-judge-layers.md](./docs/adr/002-harness-and-judge-layers.md) — Harness spine and deterministic/LLM judge layers
- [docs/adr/003-determinist-eval-gates.md](./docs/adr/003-determinist-eval-gates.md) — Deterministic eval gates and immutable rollouts
- [docs/adr/004-c6-c7-architecture.md](./docs/adr/004-c6-c7-architecture.md) — Expert Ops UI (C6) and Ecosystem Flywheel (C7)
- [docs/runbook_c5.md](./docs/runbook_c5.md) — Training, gating, divergence triage, and flywheel operations
- [docs/ops_ui_observability.md](./docs/ops_ui_observability.md) — Local LGTM stack, Grafana dashboards, and OTLP correlation

## License

[Apache-2.0](./LICENSE)
