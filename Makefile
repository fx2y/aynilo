.PHONY: fmt lint type test gen smoke gen-check ci gate gate-local tutorial-check tutorial-signoff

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

# C5.W4.T7: tutorial coherence + executable runbook checker.
tutorial-check:   ; uv run python tools/tutorial_guard.py --db spec-0/03-tutorial.sqlite --summary .tmp/tutorial_guard/check.json
tutorial-signoff: ; uv run python tools/tutorial_guard.py --db spec-0/03-tutorial.sqlite --execute --summary .tmp/tutorial_guard/summary.json
