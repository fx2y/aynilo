# C5 Runbook: Scale Training + Ruthless Gating

## Bootstrap (C5.W1.T4)

```bash
# Clone, sync deps, optional auth, smoke-validate rl.toml
bash jobs/bootstrap_c5.sh
# Dev mode (skip auth):
bash jobs/bootstrap_c5.sh --dry-run
```

Auth hooks (no-op when creds absent):
- `WANDB_API_KEY`: enables `wandb login`
- `HF_TOKEN`: enables `huggingface-cli login`

## Gate (C5.K4 — single gate path)

```bash
# Local: mirror CI gate on same inputs
make gate-local NEW=eval_reports/<run>/<step>.json BASE=eval_reports/<run>/base.json
# CI: same target via GitHub Actions gate job
make gate NEW=<new> BASE=<base>
```

**One gate path.** Do NOT create shadow scripts outside Makefile/ci.yml.

## Advantage health (C5.W2.T5)

`EvalReport.advantage_ratio` = fraction of steps with non-zero advantage.
`-1.0` = unknown/unavailable (training not instrumented).
Gate surfaces `advantage_ratio < 0.1` as early-warning for sparse-reward collapse.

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

## Checkpoint cadence policy (C5.W5.T4)

**Every checkpoint MUST be evaluated before acceptance.** No un-gated promotion. (C5.K2)

### Early phase: dense checkpoints
- Save every **N** gradient steps (e.g., every 100 steps) while reward is still volatile.
- Evaluate `latest` and `last_good` after every save.
- Gate both: `make gate NEW=eval_reports/$RUN/$STEP.json BASE=eval_reports/$RUN/last_good.json`
- Promote to `last_good` only when gate passes.

### Late phase: sparse checkpoints
- Once reward plateau is reached (< 0.005 improvement over 5 gates), shift to every **M** steps (e.g., every 500 steps).
- Always evaluate `latest` vs `last_good`; never skip the gate.
- Archive intermediate checkpoints to object storage before overwriting.

### Invariant: no ungated promotion
```
checkpoint → eval → gate → (pass) → promote last_good
                         → (fail) → discard + triage
```

### ci/run_eval.sh: evaluating last_good
```bash
bash ci/run_eval.sh --model $LAST_GOOD_PATH --step last_good --run-id $RUN_ID
bash ci/run_eval.sh --model $LATEST_PATH    --step latest    --run-id $RUN_ID
make gate NEW=eval_reports/$RUN_ID/latest.json BASE=eval_reports/$RUN_ID/last_good.json
```

---

## C7 Flywheel Ops (C7.W8.T3)

### Daily flywheel command

One command: mine failures → scaffold tasks → quality check → registry → PR (dry-run/live).

```bash
# Dry-run (safe; no git/gh mutations)
bash jobs/flywheel_daily.sh --date $(date +%F) --dry-run

# Live (requires gh CLI + tokens external)
bash jobs/flywheel_daily.sh --date $(date +%F) --store runs/ --top 5
```

Emits: `artifacts/flywheel_daily/<date>/manifest.json`, `manifest_digest.txt`

### Gate-path integration (C7.K7: single gate path)

Flywheel-generated tasks are promoted **only** through the existing metric gate. No shadow gates.

```bash
# After training flywheel tasks:
make gate-local NEW=eval_reports/<run>/pr.json BASE=ci/baseline_last_good.json OUT=artifacts/flywheel_daily/$DATE/gate_diff.json
```

Or with `--gate-after-train` flag (prints the exact command):

```bash
bash jobs/flywheel_daily.sh --gate-after-train --dry-run
```

### /jobs ignore mitigation (C7.W8.T5)

`/jobs/` is gitignored. New scripts must be force-tracked:

```bash
git add -f jobs/flywheel_daily.sh
```

Behavioral contracts are enforced via `tests/ci/test_flywheel_daily.py` — any drift in jobs is observable through CI failures even if the script is temporarily untracked.

---

## C7 Promotion Policy (C7.W8.T6)

### Protocol: baseline_base / last_good

- `ci/baseline_base.json` — immutable floor sentinel; never updated automatically.
- `ci/baseline_last_good.json` — promoted only after full gate path passes.

### Invariant: no ungated promotion for flywheel tasks

```
flywheel → scaffold → check → gate(metric_gate.py) → (pass) → promote last_good
                                                    → (fail) → discard + retry
```

### last_good update procedure

```bash
# After gate passes (rc=0):
cp eval_reports/<run>/<step>.json ci/baseline_last_good.json
uv run pytest -q tests/ci/test_baselines.py
git add ci/baseline_last_good.json && git commit -m "bump last_good: <run>/<step>"
```

**Never** bypass `baseline_base` floor or gate thresholds. Gate must pass before any `last_good` update.
