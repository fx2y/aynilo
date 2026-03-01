# Runtime

- **Containers**: Local PID1=`sleep infinity`; cmds via `exec`. Shared `/work` dir.
- **Concurrency**: `anyio.create_task_group()` drains streams (no deadlocks). Modal=strict asyncio + ephemeral `App.lookup.aio` (no trio).
- **Subprocesses**: `argv` built pre-execution. Parse failures raise `ParityParseError` (never silent 0).
- **Style**: Imports top-of-file. NO `noqa: E402`. NO dead constants. Explicit loops/case-match for flags. NO `Any`.
- **Tutorial & CI**: Live paths explicit/guarded. `tutorial_guard.py` enforces executable drift checks. `make ci` is `.PHONY`.