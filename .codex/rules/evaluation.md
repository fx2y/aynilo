# Evaluation

- **Deterministic Judge**: Total execution over infra faults. Priority: `ENV_ERROR` > `TIMEOUT` > `TEST_FAIL`. Normalizes OS faults completely.
- **LLM Judge**: Strict JSON. Fail-fast `LLM_JUDGE_PARSE` on prose. Deep-validate payload sizes/types. Median-of-N scoring. Task-local waiver+sentinel parse-checked.
- **Gates & Drift**: Metric gates fail-closed. Reject Pearson/variance drift (constant sentinels=NaN=pass). CI single executable gate path.
- **Economics**: First-class metrics (`cost_usd=0.0`, `advantage_ratio=-1.0`). Never `None`. Reward functions execute unconditionally; `weight=0` still emits metrics.
- **Hermetic Testing**: Single truth `conftest.py`. Zero module-level side-effects. JSON fixtures strictly via `json.dumps`/`loads` (no `repr()`).