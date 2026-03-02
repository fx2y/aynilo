# Runtime

- **Execution Engine**: Local PID1=`sleep infinity`; commands via `exec`. Shared `/work` dir. Modal = strict asyncio + ephemeral `App.lookup.aio` (no trio).
- **Concurrency & IO**: `anyio.create_task_group()` for concurrent stream draining. `argv` built pre-execution. Parse failures raise explicitly (`ParityParseError`), never silent `0`. Pure subprocess shims.
- **Web UI (Ops)**: Next.js manually bootstrapped. Force-dynamic route handlers. Zod runtime validation. `upstreamFetch` with error normalization. VirtualList for >200 items. Manual shadcn.
- **CLI & Pipelines**: Explicit case-match loops for shell flags. Pure Python wrappers > raw shell. Deterministic git ops (sorted branches, no-amend). `make ci` is `.PHONY`. Live paths explicit/guarded.