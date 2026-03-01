# ADR 002: Harness & Judge Layers

## 1. Stance & Boundaries
**Mandate:** Zero infrastructure reinvention. The kernel executes; the harness orchestrates external binaries (`harbor`, `tb`); the judge scores.
- **`contracts/`**: Pure schemas, strict JSON, SHA-256 Content-Addressed IDs (CIDs). Zero infra/network deps.
- **`runtime/`**: Provider-agnostic one-shot execution (`local`, `modal`). Total over faults.
- **`harness/`**: Pure shell boundary. YAML parsing stops here. Enforces run store layout and normalization.
- **`judge/`**: Deterministic-first scoring. Hard LLM boundaries. Separation of infra `RunStatus` from logical `JudgeVerdict`.

**Extension Seams (Only 3):** `SandboxProvider`, `DatasetAdapter`, `JudgeAdapter` (all `@runtime_checkable Protocol`).

## 2. Purity & CID Determinism
**CID Invariant:** Pre-coercion dicts cause hash instability. CIDs are computed in `model_validator(mode='after')` using post-coercion `model_dump(mode='json')`. Frozen models bypassed cleanly via `object.__setattr__(self, id_field, computed)`.
**Golden Drift:** `schemas/` and `examples/` are auto-regenerated committed goldens. Any structural schema change without lockstep example generation fails `make ci`.
**Safe Artifact Names:** Treat output `ArtifactRef.name` purely as path-safe basenames. No separators, no `..`. Reject path-traversals immediately; do not attempt normalization.

## 3. Harness Spine (C2)
- **Harbor Shelling:** `harbor_exec` is a pure subprocess boundary. Full replay context (`argv`, `cwd`, `harbor_version`, `sanitized_env`) is persisted to `run.json`.
- **TaskSet Expansion:** `taskset.yaml` translates to pure `TaskSetSpec`. Expansion is a strict cartesian product `(seeds × includes)`, sorted definitively by `(dataset_ref, seed, include)`, capped post-sort.
- **Store Layout:** `RunStore` touches `trace.jsonl` early, dictating the `run.json`, `raw/`, and `artifacts/` layout. Raw Harbor stdout/stderr blobs are written *before* normalizer attempts digestion—ensures normalizer crashes remain debuggable.
- **Normalizer Zero-Drop:** `trace_row_from_event` preserves original event payloads inside `raw: event`. Event `task_id` and `task_version` strictly override parameter fallbacks. Missing both fails fast. Diffing strips `trace_id/meta` and normalizes `t=0`.
- **Task Anatomy & Linting:** Pure-python `TaskDir` and `TaskManifest` enforce Terminal-Bench standards. `lint_task` operates strictly: `manifest` -> `build` -> `oracle` -> `tests`. Failures yield structured 3-tuples (stage, stdout_tail, stderr_tail).
- **Adapter Parity:** Adapters (`adapters/_template`) run explicit parity tests. Parity `ParityParseError` fails loud on non-0 exits or missing JSON metrics; zero silent `0.0` fallbacks.

## 4. Judge Paths & LLM Constraints (C3)
- **Deterministic E2E:** Default judge executes `run-tests.sh` or `pytest -q`. Total over infra faults. Reason normalization priority: `ENV_ERROR` > `TIMEOUT` > `TEST_FAIL` > `PASS`.
- **Strict Opt-In Waiver:** `JudgeSpec` eliminates flat optionals (`DeterministicJudgeConfig` vs `LLMJudgeConfig`). Tasks requesting LLMs *must* supply `waiver` and `sentinel_set` in `task.yaml`, enforced entirely at parse time.
- **LLM Parse Hostility:** `parse_llm_verdict` demands strict JSON. Prose output, missing fields, or nested violations immediately yield `LLM_JUDGE_PARSE`. Fallbacks/retries are banned. `n=3` aggregation uses strict median index (`sorted[n//2]`). Hard size gates on `rationale_short` (≤2000), `evidence` (≤50), and `tags` (≤50).
- **Sentinel Drift Gate:** Calibration policy is an executable gate. Computes `pstdev` and Pearson correlation vs expected scores. Denominator 0 (constant expected) skips correlation but gates standard deviation.
- **Reward Algebra:** `evaluate_bundle` iterates all functions blindly. Weight `0.0` injects functions purely as metrics without skewing the aggregated reward payload.
- **Verdict Transport:** `ResultSpec.verdict` and `Step.judge` are additive. `RunStatus` (infra/process state) never absorbs task-level logic verdicts.
- **Artifact Digestion:** Log tails (`n=200`), JUnit XML, and repros are saved via a content-addressed `ArtifactStore` (sharded at `root/digest[:2]/digest`). Contracts reference strings (`dict[str, str]`); inline blob inflation is prohibited.

## 5. Walkthroughs & Idioms

### The "No-Mock" Gate Doctrine
Mocking is banned outside of specific CI unit tests (`StubJudgeAdapter`, `MockSandbox` in `conftest.py`). Validation must use live, testable paths.
```bash
# 1. Base Lock Gate
uv sync --locked && make ci

# 2. Live Runtime Slice (No Mocks)
uv run pytest -ra tests/runtime/test_local_provider.py 
                  tests/runtime/test_modal_provider.py 
                  tests/runtime/test_provider_parity.py

# 3. Deterministic Gate Slice
uv run pytest -ra tests/judge/test_deterministic.py 
                  tests/harness/test_e2e_judge.py
```

### Protocol Seam Binding
Extend via `@runtime_checkable` Protocol bindings.
```python
@runtime_checkable
class JudgeAdapter(Protocol):
    async def evaluate(self, payload: dict, config: LLMJudgeConfig) -> dict: ...
```

### Reward vs Metric Decoupling
Reward values remain purely mathematical and declarative.
```python
# evaluate_bundle([("pass", 1.0, f_pass), ("steps", 0.0, f_steps)], ctx)
# 'steps' is computed and returned in the metrics dict, but weight 0.0 means
# the final aggregated reward float remains strictly tied to 'pass'.
```

### Content-Addressed Artifacts Resolution
Never inline artifacts; reference by SHA-256 string.
```python
# Artifact names must be path-safe basenames.
# No separators, no `..`. Invalid paths are dropped, not normalized.
digest = artifact_store.put(tail_log(path, n=200))
# Contract only stores 'digest', not the raw bytes. Lookup via O(1) shard path.
```
