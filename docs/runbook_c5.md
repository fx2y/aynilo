# C5 Runbook: Scale Training + Ruthless Gating

## Hard constraints (C5.K1: No custom trainer)

- **prime-rl is the training runtime of record.** Local code MUST NOT implement a training loop, orchestrator, or inference engine.
- Local code scope: env bridge (`envs/`), gate logic (`tools/metric_gate.py`), config (`experiments/c5/rl.toml`), shell wrappers (`jobs/`).
- Any new file in `experiments/`, `jobs/`, or `tools/` that reimplements RL internals is a violation. Reject in review.

## C5.W5.T2 — Scale by bottleneck evidence

### Principle

Only raise a scale knob when you have a before/after throughput measurement justifying it.

### Scale knobs order (S5.14)

```
batch_size -> rollouts_per_example -> async_level
```

**Never skip ahead.** If `batch_size` headroom exists, fill it before touching `rollouts_per_example`.

### Decision log format

Every scaling change MUST be logged as:

```toml
# scaling_decision.toml (append-only)
[[change]]
date = "2026-03-01"
knob = "batch_size"
before = 8
after = 16
throughput_before = "12.3 tok/s"
throughput_after = "24.1 tok/s"
report_before = "eval_reports/run_abc/step_100.json"
report_after = "eval_reports/run_abc/step_200.json"
rationale = "GPU util at 45% before; doubling batch brought to 89%."
```

### Measurement procedure

1. Run `uv run vf-eval` on sentinel set; capture `latency_s` + `cost_usd` in report.
2. Run prime-rl with current knob; capture `tokens_per_second` from trainer stdout.
3. Change **one** knob; repeat steps 1-2.
4. Gate new report vs old: `make gate NEW=<new> BASE=<old>`.
5. If gate passes AND throughput improves → commit scaling_decision.toml entry.

### eval_reports/ layout

```
eval_reports/
  <run_id>/
    <step>.json        # eval report (score, cost_usd, latency_s, tokens_per_second)
    <step>_diff.json   # gate diff vs previous checkpoint
```

Reports are immutable once written. Never overwrite; use new step index.

## Checkpoint eval protocol

After each checkpoint:
1. Spin inference server pointing at checkpoint.
2. `uv run vf-eval aynilo-bridge -m $MODEL -b $BASE_URL -n 20 --cfg experiments/c5/rl.toml > eval_reports/$RUN/$STEP.json`
3. `make gate NEW=eval_reports/$RUN/$STEP.json BASE=eval_reports/$RUN/base.json`
4. Fail merge on gate failure (`score < baseline - 0.02` OR cost/latency ratio > 1.10).

## Divergence triage

See `jobs/divergence_triage.sh` — generates `divergence.toml` with conservative hyperparams.
Run on reward spike or loss explosion. Settings: `max_tokens=128, lr=5e-7, clip_ratio=0.3, disable_llm=true`.

## Single-GPU debug baseline (C5.W5.T1)

```bash
uv run trainer @ experiments/c5/rl.toml   # single-node train
uv run inference @ experiments/c5/rl.toml # inference server
```

Scale only after confirming GPU utilization > 80% on single GPU.
