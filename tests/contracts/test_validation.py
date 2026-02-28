"""Validation tests: extra=forbid, CID integrity, defaults."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from contracts.judge import JudgeMode, JudgeSpec, LLMJudgeConfig
from contracts.run import RunSpec
from contracts.shared import RunStatus
from contracts.task import TaskSpec
from contracts.taskset import TaskSetParams, TaskSetSpec
from contracts.trace import TraceSpec

_IMG = "ghcr.io/aynilo/base@sha256:" + "a" * 64


def _task(**kw: object) -> TaskSpec:
    defaults: dict[str, object] = dict(name="t", version="0.1.0", image=_IMG, cmd=["echo"])
    defaults.update(kw)
    return TaskSpec(**defaults)  # type: ignore[arg-type]


class TestExtraForbid:
    def test_task_rejects_unknown(self) -> None:
        with pytest.raises(ValidationError):
            TaskSpec.model_validate(
                {"name": "t", "version": "0.1.0", "image": _IMG, "cmd": ["x"], "bogus": 1}
            )

    def test_run_rejects_unknown(self) -> None:
        with pytest.raises(ValidationError):
            RunSpec.model_validate({"bogus": 99})

    def test_judge_rejects_unknown(self) -> None:
        with pytest.raises(ValidationError):
            JudgeSpec.model_validate({"bogus": "x"})


class TestCIDIntegrity:
    def test_task_id_deterministic(self) -> None:
        t1 = _task()
        t2 = _task()
        assert t1.task_id == t2.task_id

    def test_task_id_changes_with_content(self) -> None:
        t1 = _task(cmd=["echo", "a"])
        t2 = _task(cmd=["echo", "b"])
        assert t1.task_id != t2.task_id

    def test_prefilled_matching_task_id_is_accepted(self) -> None:
        task = _task()
        echoed = TaskSpec(**task.model_dump(mode="json"))
        assert echoed.task_id == task.task_id

    def test_supplied_task_id_mismatch_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="id mismatch"):
            _task(task_id="deadbeef")

    def test_supplied_run_id_mismatch_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="id mismatch"):
            RunSpec(run_id="deadbeef")

    def test_supplied_judge_id_mismatch_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="id mismatch"):
            JudgeSpec(judge_id="deadbeef")

    def test_supplied_trace_id_mismatch_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="id mismatch"):
            TraceSpec(run_id="r1", trace_id="deadbeef")


class TestDefaults:
    def test_judge_default_deterministic(self) -> None:
        j = JudgeSpec()
        assert j.mode == JudgeMode.DETERMINISTIC
        assert j.is_deterministic
        assert j.llm is None

    def test_judge_llm_requires_llm_config(self) -> None:
        with pytest.raises(Exception, match="llm"):
            JudgeSpec(mode=JudgeMode.LLM)

    def test_judge_llm_requires_model(self) -> None:
        with pytest.raises(Exception, match="model"):
            JudgeSpec(mode=JudgeMode.LLM, llm={"model": "", "rubric_id": "rubric/v1"})

    def test_judge_llm_requires_rubric_id(self) -> None:
        with pytest.raises(Exception, match="rubric_id"):
            JudgeSpec(mode=JudgeMode.LLM, llm={"model": "gpt-4o", "rubric_id": ""})

    def test_judge_llm_valid_with_model_and_rubric(self) -> None:
        j = JudgeSpec(
            mode=JudgeMode.LLM,
            llm=LLMJudgeConfig(model="gpt-4.1-mini", rubric_id="rubric/v1"),
        )
        assert j.mode == JudgeMode.LLM
        assert not j.is_deterministic
        assert j.llm is not None
        assert j.llm.n == 3  # default

    def test_image_must_be_digest_pinned(self) -> None:
        with pytest.raises(Exception, match="digest-pinned"):
            _task(image="ghcr.io/aynilo/base:latest")

    def test_run_status_enum_values(self) -> None:
        assert RunStatus.SUCCESS.value == "success"
        assert RunStatus.TIMEOUT.value == "timeout"

    def test_input_artifact_name_rejects_traversal(self) -> None:
        with pytest.raises(ValidationError, match="artifact name"):
            _task(inputs=[{"name": "../passwd", "sha256": "a" * 64}])

    def test_output_path_rejects_parent_traversal(self) -> None:
        with pytest.raises(ValidationError, match="output path"):
            _task(outputs=["../../etc/passwd"])


class TestTaskSetSpec:
    def _ts(self, **kw: object) -> TaskSetSpec:
        defaults: dict[str, object] = dict(name="smoke", dataset_ref="tb@2.0")
        defaults.update(kw)
        return TaskSetSpec(**defaults)  # type: ignore[arg-type]

    def test_taskset_id_deterministic(self) -> None:
        assert self._ts().taskset_id == self._ts().taskset_id

    def test_taskset_id_changes_with_content(self) -> None:
        assert self._ts(dataset_ref="a").taskset_id != self._ts(dataset_ref="b").taskset_id

    def test_prefilled_matching_id_accepted(self) -> None:
        ts = self._ts()
        echoed = TaskSetSpec(**ts.model_dump(mode="json"))
        assert echoed.taskset_id == ts.taskset_id

    def test_prefilled_mismatched_id_rejected(self) -> None:
        with pytest.raises(ValidationError, match="id mismatch"):
            self._ts(taskset_id="deadbeef")

    def test_rejects_unknown_fields(self) -> None:
        with pytest.raises(ValidationError):
            TaskSetSpec.model_validate({"name": "x", "dataset_ref": "y", "bogus": 1})

    def test_default_params(self) -> None:
        ts = self._ts()
        assert ts.params.seeds == [0]
        assert ts.params.max_tasks == 0
        assert ts.params.concurrency == 1

    def test_seeds_preserved(self) -> None:
        ts = self._ts(params=TaskSetParams(seeds=[1, 2, 3]))
        assert ts.params.seeds == [1, 2, 3]
