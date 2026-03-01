# Aynilo Codex

**Goal**: Ultra-terse, opinionated directives compounding iterations.
**Mandate**: Read `.codex/rules/*` BEFORE touching code.

1. **Purity**: Contracts = frozen Pydantic -> JSON. CID via `object.__setattr__` in `mode='after'`. Zero infra deps.
2. **Determinism**: SHA256 CAS CIDs. Additive schema bumps; regen goldens pre-commit. `uv sync --locked` & `make ci` = truth.
3. **Totality**: Catch OS/infra faults. Return normalized structs (`ResultSpec(status=ERROR)`). Never throw across boundaries.
4. **Protocols**: Boundaries = `@runtime_checkable Protocol`. Signatures take/return Protocols, never concretes.
5. **Observability**: Sentinels (`-1.0`, `0.0`) > `None`. Explicit bounds (`Literal`, `ge`). No `Any` pollution.
