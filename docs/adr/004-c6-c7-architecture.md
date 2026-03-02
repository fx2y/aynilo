# ADR 004: Cycle 6 (Expert UX) & Cycle 7 (Ecosystem Flywheel)

**Status**: Shipped & Locked
**Date**: 2026-03-02
**Context**: Delivery of `spec-0/04-spec.md` additive lanes: C6 (Expert Ops UI) and C7 (Task Ecosystem Flywheel).

## 1. Architectural Stance & Tenets

*   **Purity**: Boundaries are hard. Re-use existing kernel primitives (`RunStore`, `EvalReport`). No DB coupling in frontend.
*   **Determinism**: CAS-first. All artifacts pinned by SHA256. Repeatable executions yield byte-identical outputs.
*   **Fail-Closed**: Silent falls to `None` or `-1.0` sentinels are forbidden. Corrupt inputs must trigger hard exits (`rc>0`).
*   **No Trainers**: Compose existing runners (`harbor`) and RL wrappers (`prime-rl`). We automate the flywheel, we don't invent inference.

---

## 2. C6: Expert Ops UI (Read-Only Projection)

**Mandate**: A trace-first expert UI with hard performance budgets and read-only immutable semantics.

### 2.1. UI Stack Lock & Boundary
*   **Stack**: Next.js 15 App Router, React 19, TS strict. **Vanilla Tailwind**, manual primitive `shadcn` (9 allowed components: `button`, `table`, `dialog`, etc.). NO interactive `dlx shadcn` prompts.
*   **Immutability**: UI is a viewer for CAS objects. It does not write to the backend. All state mutations stay CLI-bound.
*   **Data Ingress**: The frontend never directly queries the backend. **Route Handlers (`app/api/*`) are the sole boundary**.
    *   *Handler Pattern*: Parse Query (Zod) -> `upstreamFetch` -> Zod Decode Response -> Normalize Error.
    *   *Caching*: Default `force-dynamic` / `no-store`. `/compare` explicitly uses `s-maxage=60` & `stale-while-revalidate=10`.
*   **Payload Bounding**: Limit enforced strictly (1 ≤ N ≤ 200). Upstream uses `Accept-Encoding: gzip`.

### 2.2. Perf & Expert Interaction
*   **Virtualization**: Lists >200 rows MUST use `@tanstack/react-virtual` (`estimateSize=28`). Tested up to 10k rows / 5k steps without frame drops.
*   **Keyboard Model**: Focus flow prioritized. `j/k` list nav, `/` search, `y` copy link, `g+*` route jump.
*   **Deep-Links**: Entire state encoded via URL params. `traceLink(id, 0)` must retain `step=0`. Compare responses cache via sorted keys (`[base, cand].sort()`).

### 2.3. Observability (Degradable)
*   **OTLP**: Explicit, optional stack via `run-lgtm.sh`. `otel.ts` injects `<NoopSpan>` if SDK missing. Zero hidden infra dependencies.
*   **Grafana Links**: URLs built strictly from canonical IDs (`NEXT_PUBLIC_GRAFANA_URL`). Dashboard taxonomy utilizes existing `judge_type` and `JudgeReason`.

**Snippet: Progressive JSON**
```tsx
// Trace details render lazily: Summary -> Expand (Depth 4) -> Raw
return collapsed ? <Summary v={v}/> : expanded ? <Pretty v={v}/> : <Raw v={v}/>;
```

---

## 3. C7: Ecosystem Flywheel (Automation Lane)

**Mandate**: Deterministic, wrapper-based ecosystem automation (Mining → Scaffold → Check → Registry → Repro → Export → PR).

### 3.1. Task Scaffold & Quality Gate
*   **Harbor Canonical**: Scaffold generator (`task new`) enforces the exact 7-file Harbor template (instruction, Dockerfile, `task.yaml`, etc.).
*   **Strict Oracle**: Unambiguous solvability check. `task check` mandates `oracle/run.sh` presence and enforces strict test execution (`tests/test.sh` takes precedence over legacy `run-tests.sh`).
*   **Flake & Resource Bounds**: `task check` loops oracle N times (fail on variance). Resource checks wrap `/usr/bin/time`; sentinel (`-1.0`) triggers a fail-closed hard exit.
*   **Anti-Cheat**: Explicit probes against test tampering and symlink abuse during the lint/build stages.

### 3.2. Registry & Artifact Lifecycle
*   **`dataset add`**: Verifies path existence and metric compute against sample runs. Lexical sorting ensures byte-identical JSON updates.
*   **Repro++**: Digest-first. `--pull-artifacts` verifies blobs (`DigestMismatchError` on SHA fail). Reconstructs failing command safely via `shlex.join`.
*   **Export**: Rollouts export maps to verifiers trajectory. Emits via `envs/sinks.py` `JsonlSink`. Uses raw `json.dumps()` (never `model_dump()` at edge, per protocol signature). Export IDs and inputs sorted for strict determinism.

### 3.3. Mining & Auto-PR Loop
*   **Failure Ingestion**: Zero-drop raw ingestion over `trace.jsonl`.
*   **Clustering**: O(1) hashing signature for clustering.
    ```python
    # Stable Signature Extraction
    sig = (task_name, err_text[:500], tuple(tool_seq[:8]))
    key = hashlib.sha256(repr(sig).encode()).hexdigest()[:16]
    ```
*   **Minimizer**: Largest-first delta-deletion until the repro oracle predicate passes.
*   **Daily Batch**: `jobs/flywheel_daily.sh` loops: `Mine -> Scaffold -> Check -> Smoke -> Registry -> git branch -> gh pr`. Enforces `tasks/add-{date}-{hash}` naming.

---

## 4. Gates & Live Proofs

No shadow release paths. Operations compose existing kernel scripts.

*   **Repo Gate**: `make ci` (Python lock, lint, mypy, pytest).
*   **C6 Ship Gate**: `make c6-gate`. Runs TS boundary, Vitest, and Playwright 13/13 (Next via `webServer`).
*   **C6 Live Proof**: `make c6-live-gate`. Demands valid `C6_LIVE_RUNS_API` to verify against real data schemas without mocks.
*   **C7 Flywheel Gate**: `make c7-gate`. Sequential validation: Quality -> Registry Portability -> Repro/Export -> Promotion Report.
*   **Runbook Integrity**: `tutorial_guard` validates static tutorial coherence (`spec-0/04-tutorial.sqlite`). Rejects stale inputs/drift.

## 5. Tacit Rules (Do Not Ignore)
1. **Pydantic**: CIDs computed in `model_validator(mode='after')` via `object.__setattr__`. Avoids coercion mismatch from `mode='before'`.
2. **Pipelines**: `pytest-anyio` + `anyio.create_task_group` required for concurrent stdout/stderr drains (deadlock prevention).
3. **Optional Imports**: External backends (Modal) lazy-imported. `try: import modal except ImportError: return 2 (skip)`.
4. **Sentinels**: Zero cost/latency yields `0.0`. Unknown advantage ratio is `-1.0`. Never convert to `None` in JSON.