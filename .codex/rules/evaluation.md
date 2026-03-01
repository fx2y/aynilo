# Evaluation

- **Deterministic Judge**: Total execution. Priority: `ENV_ERROR` > `TIMEOUT` > `TEST_FAIL`. Normalizes OS faults.
- **LLM Judge**: Strict JSON. Fail-fast `LLM_JUDGE_PARSE` on prose. Deep-validate payload sizes. Median-of-N scoring.
- **Gates**: LLM waiver+sentinel parse-checked. Reject Pearson/variance drift (constant sentinels=NaN=pass). Metric gates fail-closed.
- **Economics**: First-class metrics (`cost_usd=0.0`, `advantage_ratio=-1.0`). No `None`. Reward fns execute unconditionally; `weight=0` -> metrics.
- **Mocks**: Single truth `conftest.py`. Zero module-level side-effects.