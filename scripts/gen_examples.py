"""Generate canonical example fixtures (one per top-level spec)."""

from __future__ import annotations

import json
from pathlib import Path

from contracts.judge import JudgeMode, JudgeSpec
from contracts.result import ResultSpec
from contracts.run import RunSpec
from contracts.shared import ArtifactRef, BudgetSpec, ResourceSpec, RunStatus
from contracts.task import TaskSpec
from contracts.trace import Step, TraceSpec

OUT = Path("examples")

_IMAGE = "ghcr.io/aynilo/base@sha256:" + "a" * 64
_TASK = TaskSpec(
    name="echo-hello",
    version="0.1.0",
    image=_IMAGE,
    cmd=["echo", "hello"],
    env={"GREETING": "hello"},
    resources=ResourceSpec(cpu=0.5, memory_mb=256),
    inputs=[ArtifactRef(name="data.tar.zst", sha256="b" * 64, size_bytes=1024)],
    outputs=["out.json"],
    timeout_s=30,
)
_RUN = RunSpec(
    task_ids=[_TASK.task_id],
    seed=42,
    provider="local",
    budget=BudgetSpec(max_tokens=4096, max_cost_usd=0.10),
    trace_mode="full",
)
_JUDGE = JudgeSpec(
    mode=JudgeMode.DETERMINISTIC,
)
_TRACE = TraceSpec(
    run_id=_RUN.run_id,
    steps=[
        Step(
            t=1740700000.0,
            state_hash="c" * 64,
            action={"type": "cmd", "cmd": ["echo", "hello"]},
            stdout="hello\n",
        )
    ],
    cost={"tokens_in": 0, "tokens_out": 0, "usd": 0.0},
)
_RESULT = ResultSpec(
    run_id=_RUN.run_id,
    task_id=_TASK.task_id,
    exit_code=0,
    status=RunStatus.SUCCESS,
    trace_id=_TRACE.trace_id,
)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    fixtures: list[tuple[str, object]] = [
        ("task", _TASK),
        ("run", _RUN),
        ("judge", _JUDGE),
        ("trace", _TRACE),
        ("result", _RESULT),
    ]
    for name, obj in fixtures:
        path = OUT / f"{name}.json"
        data = obj.model_dump(mode="json")  # type: ignore[attr-defined]
        path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        print(f"  wrote {path}")


if __name__ == "__main__":
    main()
