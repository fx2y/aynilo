# Aynilo Agent Codex

Ultra-terse, ultra-opinionated directives for compounding quality across unknown iterations.
Read `.codex/rules/*` before touching code.

## Core Tenets
1. **Purity**: `contracts/` is pure Python. Zero infra deps.
2. **Determinism**: Frozen Pydantic models. Content-addressed IDs (CIDs). Immutability over tags (`sha256` only, no `:latest`).
3. **Totality**: `run_task` is total over infra faults. Returns `ERROR` + stderr. Never throw.
4. **Protocols**: `SandboxProvider` ABI is `typing.Protocol`.
5. **Shared State**: `/work` is the universal container working dir.
6. **Tooling**: `make ci` is the single gate. `uv sync --locked` is truth. Goldens (`schemas/`, `examples/`) are committed.
