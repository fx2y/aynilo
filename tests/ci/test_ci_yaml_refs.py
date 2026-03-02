"""Tests: CI YAML references valid jobs, steps, and gate logic (C5.W4.T1)."""

from __future__ import annotations

from pathlib import Path

import yaml

_CI_PATH = Path(__file__).parent.parent.parent / ".github" / "workflows" / "ci.yml"


def _load() -> dict[object, object]:
    return yaml.safe_load(_CI_PATH.read_text())  # type: ignore[return-value]


class TestCIYamlStructure:
    def test_file_exists(self) -> None:
        assert _CI_PATH.exists()

    def test_has_test_job(self) -> None:
        ci = _load()
        assert "test" in ci["jobs"]

    def test_has_gate_job(self) -> None:
        ci = _load()
        assert "gate" in ci["jobs"]

    def test_gate_needs_test(self) -> None:
        ci = _load()
        gate = ci["jobs"]["gate"]
        needs = gate.get("needs", [])
        if isinstance(needs, str):
            needs = [needs]
        assert "test" in needs

    def test_gate_runs_c7_aggregate_target(self) -> None:
        ci = _load()
        steps = ci["jobs"]["gate"]["steps"]
        cmds = [s.get("run", "") for s in steps if "run" in s]
        assert any("make c7-gate" in cmd for cmd in cmds)

    def test_test_job_bootstraps_node_for_c6(self) -> None:
        ci = _load()
        steps = ci["jobs"]["test"]["steps"]
        uses = [s.get("uses", "") for s in steps if "uses" in s]
        assert any("actions/setup-node" in str(step) for step in uses)
        assert any("pnpm/action-setup" in str(step) for step in uses)

    def test_test_job_runs_c6_gate(self) -> None:
        ci = _load()
        steps = ci["jobs"]["test"]["steps"]
        cmds = [s.get("run", "") for s in steps if "run" in s]
        assert any("make c6-gate" in cmd for cmd in cmds)

    def test_gate_uploads_artifact(self) -> None:
        ci = _load()
        steps = ci["jobs"]["gate"]["steps"]
        upload_steps = [s for s in steps if "upload-artifact" in str(s.get("uses", ""))]
        assert len(upload_steps) >= 1

    def test_test_job_runs_mypy_on_envs(self) -> None:
        ci = _load()
        steps = ci["jobs"]["test"]["steps"]
        cmds = [s.get("run", "") for s in steps if "run" in s]
        mypy_cmds = [c for c in cmds if "mypy" in c]
        assert mypy_cmds
        assert any("envs" in c for c in mypy_cmds)

    def test_test_job_runs_tutorial_guard(self) -> None:
        ci = _load()
        steps = ci["jobs"]["test"]["steps"]
        cmds = [s.get("run", "") for s in steps if "run" in s]
        tutorial_cmds = [c for c in cmds if "tutorial_guard.py" in c]
        assert tutorial_cmds
        assert any("spec-0/03-tutorial.sqlite" in c for c in tutorial_cmds)

    def test_gate_pr_only(self) -> None:
        ci = _load()
        gate = ci["jobs"]["gate"]
        cond = gate.get("if", "")
        assert "pull_request" in str(cond)

    def test_no_stale_gate_paths(self) -> None:
        text = _CI_PATH.read_text()
        assert "ci/baseline.json" not in text
        assert "ci/report.json" not in text
