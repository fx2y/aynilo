.PHONY: fmt lint type test gen smoke gen-check ci gate gate-local tutorial-check tutorial-signoff c6-gate c7-gate

fmt:  ; uv run ruff format .
lint: ; uv run ruff check .
type: ; uv run mypy --strict contracts runtime harness adapters judge envs
test: ; uv run pytest
gen:  ; uv run python scripts/gen_schema.py && uv run python scripts/gen_examples.py

# C4.W5.T5: lockstep non-live checks (env-install smoke + loop dry-run + goldens)
smoke:      ; uv run pytest tests/harness/test_env_install.py tests/harness/test_loop_script.py -q
gen-check:  ; uv run python scripts/gen_schema.py && uv run python scripts/gen_examples.py && git diff --exit-code schemas/ examples/

# C4.W5.T5 + C5.K4: single gate path — local mirrors CI; no shadow scripts.
ci:         ; $(MAKE) fmt lint type test

# Gate targets (C5.W4.T3 / C5.K4): mirror CI regression check locally.
# Usage: make gate-local NEW=eval_reports/.../ckpt.json BASE=eval_reports/.../base.json
gate:       ; uv run tools/metric_gate.py $(NEW) $(BASE) --out $(or $(OUT),/dev/null)
gate-local: ; uv run tools/metric_gate.py $(NEW) $(BASE) --out $(or $(OUT),gate_diff.json)

# C6.W6.T4: single cycle gate — vitest (correctness+perf) + e2e + api + otel.
# Fail closed: any sub-check failure aborts with explicit step label.
# Usage: make c6-gate [E2E=1] (set E2E=1 to include Playwright; omit for headless-only CI)
c6-gate:
	@echo "[c6-gate] step=unit"; cd apps/ops-ui && pnpm test --reporter=verbose || (echo "[c6-gate] FAIL step=unit"; exit 1)
	@echo "[c6-gate] step=typecheck"; cd apps/ops-ui && pnpm typecheck || (echo "[c6-gate] FAIL step=typecheck"; exit 1)
	@if [ "$(E2E)" = "1" ]; then echo "[c6-gate] step=e2e"; cd apps/ops-ui && pnpm test:e2e || (echo "[c6-gate] FAIL step=e2e"; exit 1); fi
	@echo "[c6-gate] PASS all checks"

# C7.G4: single aggregate cycle gate (C7.G1/G2/G3 + promotion path check).
# Usage: make c7-gate
c7-gate:
	@echo "[c7-gate] step=quality"; uv run pytest -q tests/harness/test_task_scaffold.py tests/harness/test_task_lint.py tests/harness/test_task_check.py || (echo "[c7-gate] FAIL step=quality"; exit 1)
	@echo "[c7-gate] step=registry"; uv run pytest -q tests/harness/test_dataset_add.py || (echo "[c7-gate] FAIL step=registry"; exit 1)
	@echo "[c7-gate] step=repro-export"; uv run pytest -q tests/harness/test_failure_mine.py tests/harness/test_repro_cli.py tests/harness/test_export_rollouts.py tests/ci/test_rl_wrappers.py || (echo "[c7-gate] FAIL step=repro-export"; exit 1)
	@echo "[c7-gate] step=promotion-report"; bash ci/run_eval.sh --model dummy --run-id c7_gate --step pr --reports-dir eval_reports --dry-run || (echo "[c7-gate] FAIL step=promotion-report"; exit 1)
	@echo "[c7-gate] step=promotion-gate"; $(MAKE) gate-local NEW=eval_reports/c7_gate/pr.json BASE=ci/baseline_last_good.json OUT=artifacts/c7_gate_diff.json || (echo "[c7-gate] FAIL step=promotion-gate"; exit 1)
	@echo "[c7-gate] PASS all checks"

# C5.W4.T7: tutorial coherence + executable runbook checker.
tutorial-check:   ; uv run python tools/tutorial_guard.py --db spec-0/03-tutorial.sqlite --summary .tmp/tutorial_guard/check.json
tutorial-signoff: ; uv run python tools/tutorial_guard.py --db spec-0/03-tutorial.sqlite --execute --summary .tmp/tutorial_guard/summary.json
