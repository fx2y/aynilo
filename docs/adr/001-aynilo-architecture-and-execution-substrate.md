# ADR 001: Execution Substrate & Content-Addressed Contracts

**Status:** Enforced
**Domain:** Embedded RLFT Kernel

## 1. Ground Truth & Architectural Constraints
- **Zero App-Layer Bleed:** Repo is strictly a typed contract library + provider-agnostic execution orchestrator. No CLI state machines, no webhooks.
- **Pure Contracts (`C0`):** `contracts/` strictly forbids `modal`, `docker`, `subprocess` imports. Pure `pydantic>=2` + `blake3`. 
- **Modal-First `SandboxProvider` ABI (`C1`):** Execution strictly mimics Modal semantics (sandbox isolate + attached exec). Local container fallback is purely for dev parity.
- **Immutable/Streaming:** No mutable defaults. No stringly-typed env configs. Stdout/stderr pipe via `anyio` concurrent stream drains—never buffered, fully backpressure-safe.

## 2. Core Mechanics

### 2.1 Contracts & Identifiers
- **CID Bypass via `model_validator`:** Frozen models reject naive ID assignment. Solved via `model_validator(mode='after')` hashing canonical JSON of the payload (sans ID), forcefully injected via `object.__setattr__`.
- **`canonical_json`:** Custom `_Encoder` handles nested Pydantic models/enums. Blocks NaN/Inf. Enforces UTF-8 + stable key sorting.
- **Goldens Gate CI:** `gen_schema.py` & `gen_examples.py` emit deterministic `.json` files. Schema drift breaks `tests/contracts/test_schema_snapshot.py`.

### 2.2 Orchestrator ABI & Streaming
- **Lifecycle Split:** 
  - `SandboxHandle`: Isolate boundaries (`.create()`, `.terminate()`)
  - `ProcessHandle`: Execution boundaries (`.exec()`, `.wait()`, `.stdout/.stderr`)
- **Deadlock-Proof Drains:** Orchestrator wraps `proc.stdout` + `proc.stderr` in `anyio.create_task_group()`. One blocked stream never stalls the other.
- **Security & Env Whitelist:** Drops host `os.environ`. Forces pure `TaskSpec.env` + runtime-owned `{"RUN_ID", "SEED"}`.
- **Artifact Cache:** Outputs mapped to path-traversal-hardened `sha256` blobs in `~/.cache/rlft/artifacts`. Providers extract pre-termination. `ResultSpec` yields pure digest refs.

### 2.3 Provider Implementations
- **Modal (Prod):** Optional dep (`modal` not in core locks). Lazy import at `.create()`. `Sandbox.exec` uses native `env=` / `workdir=`. Preflight asserts active `~/.modal.toml` profile.
- **Local (Parity):** Shells out to `docker` or `podman`. Isolates PID1 (`sleep infinity`) to duct-tape signal weirdness. User commands map to attached `exec`.
- **Parity E2E Gate:** `test_provider_parity.py` runs identical `TaskSpec` on Modal & Local. Canonical trace diff strictly asserts equal stdout/stderr/exit code, stripping only `trace_id`, `run_id`, `meta`, `t`, `state_hash`.

## 3. Snippets & Grounded Templates

**Model Foundation (`contracts/base.py`)**
```python
class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
class Versioned(Model):
    schema_version: Literal["0.1"] = "0.1"
```

**CID Extraction (`contracts/ids.py`)**
```python
def cid_body(data: dict[str, Any], *id_keys: str) -> str:
    body = {k: v for k, v in data.items() if k not in id_keys}
    return blake3(canonical_json(body)).hexdigest()
```

**Provider-Agnostic Orchestrator (`runtime/orchestrator.py`)**
```python
async def run_task(provider: SandboxProvider, task: TaskSpec):
    sbx = await provider.create(task)
    proc = await sbx.exec(task.cmd, timeout_s=task.timeout_s, env=task.env)
    code, out, err = await drain(proc)
    return build_result(task, code, out, err)

# Async drain prevents deadlocks
async with anyio.create_task_group() as tg:
    tg.start_soon(read_all, proc.stdout, out)
    tg.start_soon(read_all, proc.stderr, err)
code = await proc.wait()
```

**Local PID1 Isolation Shim (`runtime/providers/local_provider.py`)**
```bash
# PID1=sleep avoids signal quirks. Shared /work dir logic.
$ENGINE run -d --rm --name "$NAME" -w /work "$IMAGE" sleep infinity
$ENGINE exec "$NAME" bash -lc 'cmd'
```

**Artifact Staging / Extraction (`runtime/assets.py`)**
```bash
# Digest pinned cache via readonly mounts
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/rlft/artifacts"
mkdir -p "$CACHE/$SHA256"
$ENGINE run -v "$CACHE:/mnt/artifacts:ro" ...
```

## 4. Runbook & Execution Matrix

| Intent | Gate/Command | Tacit Knowledge / Assertion |
|---|---|---|
| **Cold Sync** | `uv sync --locked && make ci` | `trio` skips expected. Fails fast if constraints violated. |
| **Goldens** | `make gen` | Contract alterations serialize cleanly to `schemas/`. |
| **Local Smoke** | `uv run pytest ...test_local_provider.py` | Validates `docker`/`podman` daemon connectivity & `exec`. |
| **Modal Smoke** | `uv run pytest ...test_modal_provider.py` | Detects `~/.modal.toml` and remote sandbox boot path. |
| **Parity Proof** | `uv run pytest ...test_provider_parity.py` | **Highest value gate**. Behavior execution parity holds firm. |
| **Data Flow** | `uv run python -c "artifacts_demo()"` | SHA256 bytes extracted seamlessly out of `/work` container. |

## 5. System Architecture & Boundaries

```mermaid
graph TD;
    API[Embed API: TaskSpec + RunSpec] --> |Validation| Orchestrator[run_task]
    Orchestrator --> |Factory Map| ABI{SandboxProvider}
    
    ABI --> |LocalProvider| LocalSbx(Docker/Podman daemon)
    LocalSbx --> |PID1: sleep infinity| LocalExec[Attached Exec]
    
    ABI --> |ModalProvider| ModalSbx(Modal Cloud)
    ModalSbx --> |App Lookup| ModalExec[Native Exec]
    
    LocalExec & ModalExec --> |stdout/stderr stream| AsyncDrain[anyio TaskGroup]
    AsyncDrain --> TraceBuilder[Append-Only TraceSpec]
    
    LocalExec & ModalExec --> |Copy Out| ArtifactManager[sha256 Blob Store]
    ArtifactManager --> ResultSpec
```