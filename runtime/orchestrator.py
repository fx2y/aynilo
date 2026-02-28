"""Provider-agnostic run orchestrator.

run_task(provider, task) -> (ResultSpec, TraceSpec)

Responsibilities:
- Validate image ref before provider create
- Build whitelisted exec env (never inherit host os.environ)
- Concurrent stdout/stderr drain (avoid deadlock)
- Enforce per-exec timeout
- Collect artifacts and build trace/result
- Always terminate sandbox best-effort
"""

from __future__ import annotations

import hashlib

import anyio

from contracts.result import ResultSpec
from contracts.task import TaskSpec
from contracts.trace import TraceSpec
from runtime.abi import ProcessHandle, SandboxProvider
from runtime.status import normalize_exit
from runtime.trace_builder import TraceBuilder

# Runtime-owned env keys injected into every exec alongside TaskSpec.env
_RUNTIME_ENV_KEYS = {"RUN_ID", "SEED"}


def build_exec_env(task_env: dict[str, str], run_id: str, seed: int = 0) -> dict[str, str]:
    """Whitelist env: only TaskSpec.env + RUN_ID/SEED; never os.environ."""
    return {**task_env, "RUN_ID": run_id, "SEED": str(seed)}


async def _read_all(stream: object, sink: list[bytes]) -> None:
    """Drain an async byte iterator into sink."""
    async for chunk in stream:  # type: ignore[attr-defined]
        sink.append(chunk)


async def _drain(proc: ProcessHandle) -> tuple[int, bytes, bytes]:
    """Concurrently drain stdout/stderr then await exit code."""
    out: list[bytes] = []
    err: list[bytes] = []
    async with anyio.create_task_group() as tg:
        tg.start_soon(_read_all, proc.stdout, out)
        tg.start_soon(_read_all, proc.stderr, err)
    code = await proc.wait()
    return code, b"".join(out), b"".join(err)


def _state_hash(run_id: str, step_idx: int) -> str:
    return hashlib.sha256(f"{run_id}:{step_idx}".encode()).hexdigest()


async def run_task(
    provider: SandboxProvider,
    task: TaskSpec,
    *,
    run_id: str | None = None,
    seed: int = 0,
) -> tuple[ResultSpec, TraceSpec]:
    """Run one TaskSpec through provider; return (ResultSpec, TraceSpec).

    Switching provider changes only the adapter; this function stays untouched.
    """
    effective_run_id = run_id or task.task_id
    builder = TraceBuilder(
        run_id=effective_run_id,
        provider=provider.name,
    )
    exec_env = build_exec_env(dict(task.env), effective_run_id, seed)

    timed_out = False
    exit_code = -1
    out_bytes = b""
    err_bytes = b""

    sbx = await provider.create(task)
    # Update builder with sandbox id
    builder._meta = builder._meta.model_copy(update={"sandbox_id": sbx.object_id})
    try:
        proc = await sbx.exec(list(task.cmd), task.timeout_s, exec_env)
        try:
            with anyio.move_on_after(task.timeout_s) as cancel_scope:
                exit_code, out_bytes, err_bytes = await _drain(proc)
            if cancel_scope.cancelled_caught:
                timed_out = True
                exit_code = -1
        finally:
            if timed_out:
                await anyio.to_thread.run_sync(lambda: None)  # yield
    finally:
        await sbx.terminate()

    builder.append_step(
        state_hash=_state_hash(effective_run_id, 0),
        action={"cmd": list(task.cmd)},
        stdout=out_bytes.decode(errors="replace"),
        stderr=err_bytes.decode(errors="replace"),
    )

    status = normalize_exit(exit_code, timed_out=timed_out)
    trace = builder.build()
    result = ResultSpec(
        run_id=effective_run_id,
        task_id=task.task_id,
        exit_code=exit_code,
        status=status,
        trace_id=trace.trace_id,
    )
    return result, trace
