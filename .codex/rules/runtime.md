# Runtime & Tooling

- **Totality**: Infra and execution fns (`run_task`, judges) MUST NEVER throw on infra faults. Catch all, normalize to `ResultSpec(status=ERROR)` or `JudgeReason` (`TIMEOUT`/`ENV_ERROR`/`TEST_FAIL`).
- **Containers**: Local PID1 = `sleep infinity`, command exec via `engine exec`. `/work` is the universal shared dir. Fail fast on unsupported mount/resource policies—never silently ignore contract fields.
- **CLI Subprocesses**: Build `argv` lists purely before execution. `harbor` requires `--n-concurrent`/`--n-tasks`. `tb` requires reading `run_metadata.json` for accuracy; throw `ParityParseError` on failure (never silently return 0).
- **Concurrency**: Use `anyio.create_task_group()` for stream draining to prevent pipe deadlocks. Modal requires ephemeral app lookup (`App.lookup.aio`) and strict asyncio (`require_asyncio` fixture).
- **Style & Quality**: Type imports MUST be top-of-file. NO `noqa: E402`. NO `Any` when types are known. `Literal` for enum schemas; `ge`/`gt` for numerical constraints. No dead constants.
- **Goldens**: `schemas/` and `examples/` are immutable truth. Drift breaks CI. Enforce lockstep regen via `pre-commit` hooks. `uv.lock` is absolute.
