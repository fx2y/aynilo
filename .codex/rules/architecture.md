# Architecture

- **Immutability**: Pydantic `frozen=True`. CID mutations ONLY via `object.__setattr__` in `model_validator(mode='after')`. Never `model_copy()` externally.
- **CAS Artifacts**: `ArtifactStore` uses SHA256-sharding (`root/hash[:2]/hash`). Trace/Results use hex digests (`dict[str,str]`). No raw paths.
- **Canonical JSON**: Use `_Encoder` for Pydantic+Enums to canonicalize `mode='before'` dicts.
- **Typing**: `@runtime_checkable Protocol`. Contravariance required (e.g., `Mapping` over `dict` for env).
- **Config SSOT**: TOML > env > CLI. Hashes bind resolved payload, not file path. Fail-closed on unknown kwargs.