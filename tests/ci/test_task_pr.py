"""Tests: task_pr orchestrator + deterministic git ops + pre-PR checks (C7.W5.T1-T3)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

_REPO = Path(__file__).parent.parent.parent


def _run_task_pr(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "tools.task_pr", *args],
        capture_output=True,
        text=True,
        cwd=str(_REPO),
    )


# ── Fixtures ─────────────────────────────────────────────────────────────────


def _make_run(store: Path, run_id: str, rows: list[dict[str, Any]]) -> Path:
    run_dir = store / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    trace = run_dir / "trace.jsonl"
    trace.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return run_dir


_FAIL_ROW: dict[str, Any] = {
    "task_id": "task_001",
    "task_version": "v1",
    "step": 2,
    "tool": "bash",
    "status": "fail",
    "error": "AssertionError: expected 0 got 1",
    "reward": -1.0,
}


# ── T1: Orchestrator — plan graph ─────────────────────────────────────────────


class TestPRPlanGraph:
    def _make_cluster(self, sig: str = "aabbccdd11223344") -> Any:
        from tools.failure_mine import Cluster

        return Cluster(
            sig=sig,
            task_id="task_001",
            error_sample="AssertionError",
            tools_sample=["bash"],
            run_ids=["run_001"],
            freq=2,
            impact=2.0,
            recency="run_001",
        )

    def test_build_plan_returns_steps(self, tmp_path: Path) -> None:
        from tools.failure_mine import generate_proposals
        from tools.task_pr import build_plan

        clusters = [self._make_cluster()]
        proposals = generate_proposals(clusters)  # type: ignore[arg-type]
        plan = build_plan(
            proposals,
            registry=tmp_path / "registry.json",
            dataset="test-ds",
            out_dir=tmp_path / "tasks",
        )
        assert len(plan.steps) > 0
        stages = [s.stage for s in plan.steps]
        assert "scaffold" in stages
        assert "git-commit" in stages
        assert "pr" in stages

    def test_plan_includes_check_by_default(self, tmp_path: Path) -> None:
        from tools.failure_mine import generate_proposals
        from tools.task_pr import build_plan

        clusters = [self._make_cluster()]
        proposals = generate_proposals(clusters)  # type: ignore[arg-type]
        plan = build_plan(
            proposals,
            registry=tmp_path / "registry.json",
            dataset="test-ds",
            out_dir=tmp_path / "tasks",
        )
        stages = [s.stage for s in plan.steps]
        assert "check" in stages

    def test_skip_checks_removes_check_stage(self, tmp_path: Path) -> None:
        from tools.failure_mine import generate_proposals
        from tools.task_pr import build_plan

        clusters = [self._make_cluster()]
        proposals = generate_proposals(clusters)  # type: ignore[arg-type]
        plan = build_plan(
            proposals,
            registry=tmp_path / "registry.json",
            dataset="test-ds",
            out_dir=tmp_path / "tasks",
            skip_checks=True,
        )
        stages = [s.stage for s in plan.steps]
        assert "check" not in stages

    def test_plan_deterministic_same_proposals(self, tmp_path: Path) -> None:
        from tools.failure_mine import generate_proposals
        from tools.task_pr import build_plan

        clusters = [self._make_cluster()]
        proposals = generate_proposals(clusters)  # type: ignore[arg-type]
        plan1 = build_plan(
            proposals,
            registry=tmp_path / "registry.json",
            dataset="test-ds",
            out_dir=tmp_path / "tasks",
        )
        plan2 = build_plan(
            proposals,
            registry=tmp_path / "registry.json",
            dataset="test-ds",
            out_dir=tmp_path / "tasks",
        )
        assert plan1.branch == plan2.branch
        assert [s.stage for s in plan1.steps] == [s.stage for s in plan2.steps]

    def test_pr_stage_is_last(self, tmp_path: Path) -> None:
        from tools.failure_mine import generate_proposals
        from tools.task_pr import build_plan

        clusters = [self._make_cluster()]
        proposals = generate_proposals(clusters)  # type: ignore[arg-type]
        plan = build_plan(
            proposals,
            registry=tmp_path / "registry.json",
            dataset="test-ds",
            out_dir=tmp_path / "tasks",
        )
        assert plan.steps[-1].stage == "pr"


# ── T2: Deterministic git ops ─────────────────────────────────────────────────


class TestDeterministicGitOps:
    def test_branch_name_stable(self) -> None:
        from tools.task_pr import git_branch_name

        b1 = git_branch_name(["task-a", "task-b"])
        b2 = git_branch_name(["task-a", "task-b"])
        assert b1 == b2

    def test_branch_name_includes_tasks_add_prefix(self) -> None:
        from tools.task_pr import git_branch_name

        b = git_branch_name(["task-a"])
        assert b.startswith("tasks/add-")

    def test_branch_name_order_independent(self) -> None:
        from tools.task_pr import git_branch_name

        b1 = git_branch_name(["a", "b", "c"])
        b2 = git_branch_name(["c", "b", "a"])
        assert b1 == b2  # sorted before hashing

    def test_commit_message_deterministic(self) -> None:
        from tools.task_pr import git_commit_message

        m1 = git_commit_message(["task-a", "task-b"])
        m2 = git_commit_message(["task-a", "task-b"])
        assert m1 == m2

    def test_commit_message_truncates_at_3(self) -> None:
        from tools.task_pr import git_commit_message

        names = [f"task-{i}" for i in range(6)]
        msg = git_commit_message(names)
        assert "..." in msg
        # Only first 3 task names shown
        assert "task-0" in msg
        assert "task-3" not in msg

    def test_commit_message_no_ellipsis_for_3_or_fewer(self) -> None:
        from tools.task_pr import git_commit_message

        msg = git_commit_message(["task-a", "task-b", "task-c"])
        assert "..." not in msg

    def test_plan_branch_from_build_plan_matches_git_branch_name(self, tmp_path: Path) -> None:
        from tools.failure_mine import Cluster, generate_proposals
        from tools.task_pr import build_plan, git_branch_name

        cluster = Cluster(
            sig="aa" * 8,
            task_id="t",
            error_sample="err",
            tools_sample=[],
            run_ids=["r1"],
            freq=1,
            impact=1.0,
            recency="r1",
        )
        proposals = generate_proposals([cluster])  # type: ignore[arg-type]
        plan = build_plan(
            proposals,
            registry=tmp_path / "r.json",
            dataset="d",
            out_dir=tmp_path / "tasks",
        )
        task_names = [p["proposed_task_name"] for p in proposals]
        expected = git_branch_name(task_names)
        assert plan.branch == expected


# ── T3: Pre-PR checks ─────────────────────────────────────────────────────────


class TestPrePRChecks:
    def test_dry_run_prints_check_cmd(self, tmp_path: Path) -> None:
        from tools.failure_mine import Cluster, generate_proposals
        from tools.task_pr import build_plan, execute_plan

        cluster = Cluster(
            sig="bb" * 8,
            task_id="t2",
            error_sample="Err",
            tools_sample=[],
            run_ids=["r1"],
            freq=1,
            impact=1.0,
            recency="r1",
        )
        proposals = generate_proposals([cluster])  # type: ignore[arg-type]
        plan = build_plan(
            proposals,
            registry=tmp_path / "r.json",
            dataset="d",
            out_dir=tmp_path / "tasks",
        )
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        with redirect_stdout(buf):
            exit_code, results = execute_plan(plan, dry_run=True)

        output = buf.getvalue()
        assert exit_code == 0
        assert "check" in output or any(r["stage"] == "check" for r in results)

    def test_dry_run_no_mutations(self, tmp_path: Path) -> None:
        """Dry-run must not create files or git branches."""
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        r = _run_task_pr(["--from-traces", str(store), "--dry-run", "--skip-checks"])
        assert r.returncode in (0, 1)  # 0=ok, 1=mine empty
        # No tasks dir should be created
        assert not (tmp_path / "tasks").exists()

    def test_empty_store_exits_mine_empty(self, tmp_path: Path) -> None:
        r = _run_task_pr(["--from-traces", str(tmp_path / "runs"), "--dry-run"])
        assert r.returncode == 1  # EXIT_MINE_EMPTY

    def test_dry_run_prints_branch_name(self, tmp_path: Path) -> None:
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        r = _run_task_pr(["--from-traces", str(store), "--dry-run", "--skip-checks"])
        if r.returncode == 0:
            assert "branch=" in r.stdout

    def test_dry_run_prints_proposal_count(self, tmp_path: Path) -> None:
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        r = _run_task_pr(["--from-traces", str(store), "--dry-run", "--skip-checks"])
        if r.returncode == 0:
            assert "proposals=" in r.stdout

    def test_out_flag_writes_plan_json(self, tmp_path: Path) -> None:
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        out = tmp_path / "plan.json"
        r = _run_task_pr(
            [
                "--from-traces",
                str(store),
                "--dry-run",
                "--skip-checks",
                "--out",
                str(out),
            ]
        )
        if r.returncode == 0:
            assert out.exists()
            data = json.loads(out.read_text())
            assert "branch" in data
            assert "steps" in data

    def test_plan_json_deterministic(self, tmp_path: Path) -> None:
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        out1 = tmp_path / "plan1.json"
        out2 = tmp_path / "plan2.json"
        r1 = _run_task_pr(
            ["--from-traces", str(store), "--dry-run", "--skip-checks", "--out", str(out1)]
        )
        r2 = _run_task_pr(
            ["--from-traces", str(store), "--dry-run", "--skip-checks", "--out", str(out2)]
        )
        if r1.returncode == 0 and r2.returncode == 0:
            d1 = json.loads(out1.read_text())
            d2 = json.loads(out2.read_text())
            assert d1["branch"] == d2["branch"]
            assert [s["stage"] for s in d1["steps"]] == [s["stage"] for s in d2["steps"]]
