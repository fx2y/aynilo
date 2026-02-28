# Architecture & Models

- **Frozen Models**: Contracts are frozen Pydantic models. Use `object.__setattr__` in `model_validator(mode='after')` to bypass immutability for CID computation.
- **CID Centralization**: Use `ensure_cid()` for ID fill-or-verify. Never short-circuit prefilled IDs.
- **Protocols**: Define ABIs as `Protocol` (not `ABC`). Return ABI types (`SandboxHandle`, `ProcessHandle`), not concrete classes.
- **Encapsulation**: Encapsulate state mutations (e.g., `_meta` in traces) in builder methods. Never `model_copy()` from outside.
- **JSON Serialization**: Use `_Encoder` (JSONEncoder subclass) for Pydantic + Enums to handle `mode='before'` raw dicts.
- **Artifacts**: Copy-out paths must be path-safe (no `..`). Store by SHA256 in cache. Results carry digests, not paths.
