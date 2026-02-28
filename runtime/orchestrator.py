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

import contextlib
import hashlib
from collections.abc import AsyncIterator

import anyio

from contracts.result import ResultSpec
from contracts.shared import RunStatus
from contracts.task import TaskSpec
from contracts.trace import TraceSpec
from runtime.abi import ProcessHandle, SandboxHandle, SandboxProvider
from runtime.assets import stage_output_path, store_blob
from runtime.status import normalize_exit
from runtime.trace_builder import TraceBuilder

# Runtime-owned env keys injected into every exec alongside TaskSpec.env
_RUNTIME_ENV_KEYS = {"RUN_ID", "SEED"}


def build_exec_env(task_env: dict[str, str], run_id: str, seed: int = 0) -> dict[str, str]:
    """Whitelist env: only TaskSpec.env + RUN_ID/SEED; never os.environ."""
    return {**task_env, "RUN_ID": run_id, "SEED": str(seed)}


async def _read_all(stream: AsyncIterator[bytes], sink: list[bytes]) -> None:
    """Drain an async byte iterator into sink."""
    async for chunk in stream:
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


def _stderr_text(err_bytes: bytes, error: str) -> str:
    stderr = err_bytes.decode(errors="replace")
    if not error:
        return stderr
    if not stderr:
        return error
    suffix = "" if stderr.endswith("\n") else "\n"
    return f"{stderr}{suffix}{error}"


def _result(
    *,
    run_id: str,
    task: TaskSpec,
    exit_code: int,
    status: RunStatus,
    trace: TraceSpec,
    artifact_refs: list[str],
    error: str = "",
) -> ResultSpec:
    return ResultSpec(
        run_id=run_id,
        task_id=task.task_id,
        exit_code=exit_code,
        status=status,
        trace_id=trace.trace_id,
        artifact_refs=list(artifact_refs),
        error=error,
    )


async def _collect_artifacts(
    sbx: SandboxHandle,
    task: TaskSpec,
    run_id: str,
) -> list[str]:
    refs: list[str] = []
    for idx, output in enumerate(task.outputs):
        _name, stage_path = stage_output_path(run_id, output, idx)
        try:
            await sbx.copy_out(output, str(stage_path))
            artifact = store_blob(stage_path, name=_name)
            refs.append(artifact.sha256)
        finally:
            with contextlib.suppress(FileNotFoundError):
                stage_path.unlink()
    return refs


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

    sbx: SandboxHandle | None = None
    timed_out = False
    exit_code = -1
    out_bytes = b""
    err_bytes = b""
    artifact_refs: list[str] = []
    error = ""

    try:
        sbx = await provider.create(task)
        builder.set_sandbox_id(sbx.object_id)
        proc = await sbx.exec(list(task.cmd), task.timeout_s, exec_env)
        with anyio.move_on_after(task.timeout_s) as cancel_scope:
            exit_code, out_bytes, err_bytes = await _drain(proc)
        if cancel_scope.cancelled_caught:
            timed_out = True
            exit_code = -1
            error = f"timed out after {task.timeout_s}s"
        else:
            artifact_refs = await _collect_artifacts(sbx, task, effective_run_id)
    except Exception as exc:
        if not timed_out:
            error = str(exc) or exc.__class__.__name__
    finally:
        if sbx is not None:
            with contextlib.suppress(Exception):
                await sbx.terminate()

    builder.append_step(
        state_hash=_state_hash(effective_run_id, 0),
        action={"cmd": list(task.cmd)},
        stdout=out_bytes.decode(errors="replace"),
        stderr=_stderr_text(err_bytes, error),
    )
    builder.set_artifacts(artifact_refs)

    status = (
        RunStatus.ERROR
        if error and not timed_out
        else normalize_exit(exit_code, timed_out=timed_out)
    )
    trace = builder.build()
    result = _result(
        run_id=effective_run_id,
        task=task,
        exit_code=exit_code,
        status=status,
        trace=trace,
        artifact_refs=artifact_refs,
        error=error,
    )
    return result, trace
