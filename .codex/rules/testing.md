# Testing & QA

- **Concurrent Drain**: Use `anyio.create_task_group()` for concurrent `stdout`/`stderr` draining to prevent deadlocks.
- **Mocks**: `MockProcess`/`MockSandbox`/`MockProvider` live strictly in `tests/runtime/conftest.py`. No per-test duplication.
- **Fixtures**: Side-effects must stay inside fixtures/functions. No module-level instantiation (`gen_examples.py`).
- **Asyncio vs Trio**: Modal async is asyncio-only. Use `require_asyncio` fixture instead of inline `sniffio` checks.
- **Skip Semantics**: Distinguish skips explicitly (package missing vs creds missing). Check `~/.modal.toml` and env vars.
- **Live Over Mocks**: Demo/test with live providers (`local`, `modal`). `MockProvider` is strictly for unit coverage.
