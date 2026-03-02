# Aynilo Codex

**Goal**: Ultra-terse, opinionated directives compounding iterations. Anticipate unknown futures via strict boundaries.
**Mandate**: Read `.codex/rules/*` BEFORE touching code.

1. **Purity & Boundaries**: Contracts = frozen Pydantic -> canonical JSON. Zero infra deps. Pass `@runtime_checkable Protocol`, never concretes.
2. **Determinism (CAS)**: SHA256 CAS CIDs. Mutate ONLY via `object.__setattr__` in `mode='after'`. Additive schema bumps; regen goldens pre-commit. `uv sync --locked` is truth.
3. **Totality & Robustness**: Catch OS/infra faults. Return normalized structs (`ResultSpec(status=ERROR)`). Never throw across boundaries. Fail-closed on unknowns.
4. **Observability**: Sentinels (`-1.0`, `0.0`) > `None`. Explicit bounds (`Literal`, `ge`). Zero `Any` pollution. Single-source `conftest.py` mocks.
5. **Style & Mechanics**: Top-of-file imports. Zero `noqa: E402`. Explicit case-match shell parsing. Fast-fail everywhere.