# Architecture

- **Immutability & CAS**: Pydantic `frozen=True`. CIDs bind to post-coercion dumps. Mutate via `object.__setattr__` in `mode='after'`. Never `model_copy()` externally. O(1) blob resolution via SHA256-sharding (`hash[:2]/hash`). Raw paths forbidden.
- **Serialization**: JSON-only in `contracts/`. YAML strictly at `harness/` edge. Use `_Encoder` for Pydantic+Enum canonical JSON.
- **State & Config**: SSOT = TOML > env > CLI. Hashes bind to resolved semantic payloads, not file paths. Fail-closed on unknown kwargs.
- **Typing & DI**: Require contravariance (`Mapping` over `dict` for envs). Inject via `@runtime_checkable Protocol`. Zero concrete coupling.
- **Resilience**: Base components must isolate IO. Favor generic abstract patterns over hardcoded paths to scale safely.