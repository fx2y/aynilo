fmt:  ; uv run ruff format .
lint: ; uv run ruff check .
type: ; uv run mypy --strict contracts runtime harness adapters judge
test: ; uv run pytest
gen:  ; uv run python scripts/gen_schema.py && uv run python scripts/gen_examples.py
ci:   ; $(MAKE) fmt lint type test

# Gate targets (C5.W4.T3): mirror CI regression check locally
# Usage: make gate-local NEW=eval_reports/.../ckpt.json BASE=eval_reports/.../base.json
gate:       ; uv run tools/metric_gate.py $(NEW) $(BASE) --out $(or $(OUT),/dev/null)
gate-local: ; uv run tools/metric_gate.py $(NEW) $(BASE) --out $(or $(OUT),gate_diff.json)
