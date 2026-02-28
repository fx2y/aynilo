fmt:  ; uv run ruff format .
lint: ; uv run ruff check .
type: ; uv run mypy --strict contracts runtime harness adapters judge
test: ; uv run pytest
gen:  ; uv run python scripts/gen_schema.py && uv run python scripts/gen_examples.py
ci:   ; $(MAKE) fmt lint type test
