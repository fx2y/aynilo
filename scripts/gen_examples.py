"""Generate canonical example fixtures (one per top-level spec)."""

from __future__ import annotations

import json
from pathlib import Path

from contracts.judge import JudgeMode, JudgeSpec
from contracts.result import ResultSpec
from contracts.rollout import RolloutEpisode, RolloutStep
from contracts.run import RunSpec
from contracts.shared import ArtifactRef, BudgetSpec, ResourceSpec, RunStatus
from contracts.task import TaskSpec
from contracts.task_metadata import TaskMetadata
from contracts.taskset import TaskSetParams, TaskSetSpec
from contracts.trace import Step, TraceSpec

OUT = Path("examples")

_IMAGE = "ghcr.io/aynilo/base@sha256:" + "a" * 64


def _build_fixtures() -> list[tuple[str, object]]:
    task = TaskSpec(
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
    run = RunSpec(
        task_ids=[task.task_id],
        seed=42,
        provider="local",
        budget=BudgetSpec(max_tokens=4096, max_cost_usd=0.10),
        trace_mode="full",
    )
    judge = JudgeSpec(mode=JudgeMode.DETERMINISTIC)
    trace = TraceSpec(
        run_id=run.run_id,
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
    result = ResultSpec(
        run_id=run.run_id,
        task_id=task.task_id,
        exit_code=0,
        status=RunStatus.SUCCESS,
        trace_id=trace.trace_id,
    )
    taskset = TaskSetSpec(
        name="tb2_smoke",
        dataset_ref="terminal-bench@2.0",
        include=["**/task.yaml"],
        params=TaskSetParams(seeds=[0], max_tasks=20, concurrency=32),
        budgets=BudgetSpec(max_steps=200),
    )
    rollout = RolloutEpisode(
        ex_id="ex_" + "b" * 60,
        steps=[
            RolloutStep(
                t=0,
                obs={"prompt": "solve x+1=3"},
                act={"cmd": ["run-tests.sh"]},
                reward=0.0,
                done=False,
                info={"tokens_in": 128, "tokens_out": 32, "latency_s": 1.2},
            ),
            RolloutStep(
                t=1,
                obs={"stdout": "PASSED\n"},
                act={},
                reward=1.0,
                done=True,
                done_reason="ok",
                info={"tokens_in": 0, "tokens_out": 0, "latency_s": 0.0},
            ),
        ],
        final_reward=1.0,
        done_reason="ok",
        info={"total_tokens_in": 128, "total_tokens_out": 32},
    )
    return [
        ("task", task),
        ("run", run),
        ("judge", judge),
        ("taskset", taskset),
        ("trace", trace),
        ("result", result),
        ("rollout", rollout),
        (
            "task_metadata",
            TaskMetadata(name="echo-hello", version="0.1", description="Echo hello world"),
        ),
    ]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, obj in _build_fixtures():
        path = OUT / f"{name}.json"
        data = obj.model_dump(mode="json")  # type: ignore[attr-defined]
        path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        print(f"  wrote {path}")


if __name__ == "__main__":
    main()
