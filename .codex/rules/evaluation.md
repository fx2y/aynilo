# Evaluation & Testing

- **Mocks & Fixtures**: Single source of truth in `tests/runtime/conftest.py`. Zero per-test duplication. Fixture side-effects MUST stay strictly inside fixtures (no module-level instantiation).
- **Deterministic Judge**: Run total. Normalization hierarchy: `env_error` > `timed_out` > `exit_code`. Dynamic `junit.xml` extraction via `artifacts_dir`.
- **LLM Judge**: Strict JSON only. Fail fast to `LLM_JUDGE_PARSE` on prose or structural deviation. Enforce deep validation on rationale/evidence sizes to prevent DoS. Use median-of-N scoring.
- **Waivers**: LLM evaluation is strictly gated. `waiver` + `sentinel_set` existence MUST be verified at parse time.
- **Drift Gate**: Reject LLM models if variance or Pearson correlation deviates from constant expected sentinel scores (`NaN` correlation passes if `stdev` is 0).
- **Reward**: `evaluate_bundle` MUST execute all reward fns unconditionally. `weight=0` yields metrics only, maintaining deterministic observability.
