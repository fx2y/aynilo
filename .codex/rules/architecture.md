# Architecture & Core

- **Purity**: `contracts/` = pure Python/Pydantic/JSON. Zero YAML/infra/net deps. YAML parsing strictly at `harness/` edges.
- **Frozen Models**: Pydantic `frozen=True`. Bypassing immutability for CID computation MUST use `object.__setattr__` in `model_validator(mode='after')`. Encapsulate mutations in builder methods; NEVER `model_copy()` externally.
- **Identity (CID)**: Use `ensure_cid()` for ID fill-or-verify. Semantic fields govern CID; schema bumps do not. NEVER short-circuit prefilled IDs.
- **Protocols**: Define ABIs as `@runtime_checkable Protocol`. Signatures MUST accept/return Protocols (e.g., `Mapping[str,str]`, `SandboxHandle`), NEVER concrete classes. Contravariance matters.
- **Artifact CAS**: `ArtifactStore` is SHA256-sharded (`root/hash[:2]/hash`). Trace/Results store only hex digests (`dict[str,str]`), NEVER raw paths. Artifact names must be path-safe (no `..`).
- **Serialization**: Use custom `_Encoder` (JSONEncoder) for Pydantic+Enums to canonicalize `mode='before'` raw dicts accurately.
