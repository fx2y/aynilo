# Aynilo Agent Codex

**Goal**: Compounding quality via ultra-terse, ultra-opinionated directives across unknown iterations.
**Mandate**: Read `.codex/rules/*` BEFORE touching any code.

## Core Tenets
1. **Purity**: Contracts are pure, frozen Pydantic models mapping cleanly to JSON. Zero infra dependencies.
2. **Determinism**: Content-addressed IDs (CIDs) via SHA256. Exact inputs yield exact outputs. Tests are hermetic.
3. **Totality**: Infrastructure is fallible; our functions are not. Never throw on execution faults; return normalized error structures.
4. **Protocols**: Boundaries are strictly defined by `@runtime_checkable Protocol` types.
5. **Truth**: `uv sync --locked` and `make ci` dictate reality. Goldens (`schemas/`, `examples/`) are committed and auto-regenerated.
