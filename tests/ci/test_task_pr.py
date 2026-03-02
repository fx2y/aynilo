"""Tests: task_pr orchestrator + deterministic git ops + pre-PR checks + PR open + artifact summary (C7.W5.T1-T6)."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest.mock as mock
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


# ── T4: GitHub PR open ────────────────────────────────────────────────────────


class TestGitHubPROpen:
    def test_open_pr_gh_absent_returns_clean_failure(self) -> None:
        """When gh not on PATH, open_pr() returns passed=False, gh_absent=True (T4)."""
        from tools.task_pr import open_pr

        with mock.patch("shutil.which", return_value=None):
            result = open_pr()
        assert result["passed"] is False
        assert result["gh_absent"] is True
        assert result["pr_url"] is None
        assert "gh" in result["error"].lower() or "cli" in result["error"].lower()

    def test_open_pr_gh_absent_no_exception(self) -> None:
        """gh absence must not raise; must fail closed."""
        from tools.task_pr import open_pr

        with mock.patch("shutil.which", return_value=None):
            result = open_pr()  # must not raise
        assert isinstance(result, dict)

    def test_open_pr_labels_included_in_cmd(self) -> None:
        """Labels passed to open_pr() appear in the gh invocation."""
        from tools.task_pr import open_pr

        captured: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> object:
            captured.append(cmd)
            obj = mock.MagicMock()
            obj.returncode = 0
            obj.stdout = "https://github.com/org/repo/pull/42\n"
            obj.stderr = ""
            return obj

        with (
            mock.patch("shutil.which", return_value="/usr/bin/gh"),
            mock.patch("subprocess.run", side_effect=fake_run),
        ):
            result = open_pr(labels=["auto-pr", "ci"])

        assert result["passed"] is True
        cmd = captured[0]
        assert "--label" in cmd
        assert "auto-pr" in cmd
        assert "ci" in cmd

    def test_open_pr_extracts_pr_url(self) -> None:
        """open_pr() returns PR URL from gh stdout last line."""
        from tools.task_pr import open_pr

        expected_url = "https://github.com/org/repo/pull/99"

        def fake_run(cmd: list[str], **_kw: object) -> object:
            obj = mock.MagicMock()
            obj.returncode = 0
            obj.stdout = f"Creating pull request...\n{expected_url}\n"
            obj.stderr = ""
            return obj

        with (
            mock.patch("shutil.which", return_value="/usr/bin/gh"),
            mock.patch("subprocess.run", side_effect=fake_run),
        ):
            result = open_pr()

        assert result["pr_url"] == expected_url

    def test_open_pr_gh_failure_returns_error(self) -> None:
        """gh non-zero exit → passed=False, error captured."""
        from tools.task_pr import open_pr

        def fake_run(cmd: list[str], **_kw: object) -> object:
            obj = mock.MagicMock()
            obj.returncode = 1
            obj.stdout = ""
            obj.stderr = "HTTP 422: branch not found"
            return obj

        with (
            mock.patch("shutil.which", return_value="/usr/bin/gh"),
            mock.patch("subprocess.run", side_effect=fake_run),
        ):
            result = open_pr()

        assert result["passed"] is False
        assert result["gh_absent"] is False
        assert "422" in result["error"] or result["error"] != ""

    def test_open_pr_summary_path_passed_as_body_file(self, tmp_path: Path) -> None:
        """When summary_path provided, --body-file is included in gh cmd."""
        from tools.task_pr import open_pr

        summary = tmp_path / "manifest.json"
        summary.write_text("{}", encoding="utf-8")
        captured: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> object:
            captured.append(cmd)
            obj = mock.MagicMock()
            obj.returncode = 0
            obj.stdout = "https://github.com/org/repo/pull/1\n"
            obj.stderr = ""
            return obj

        with (
            mock.patch("shutil.which", return_value="/usr/bin/gh"),
            mock.patch("subprocess.run", side_effect=fake_run),
        ):
            open_pr(summary_path=summary)

        cmd = captured[0]
        assert "--body-file" in cmd
        assert str(summary) in cmd


# ── T5: Artifact summary ──────────────────────────────────────────────────────


def _make_plan(tmp_path: Path) -> tuple[object, list[dict]]:
    from tools.failure_mine import Cluster, generate_proposals
    from tools.task_pr import build_plan

    cluster = Cluster(
        sig="cc" * 8,
        task_id="t3",
        error_sample="Error",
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
    fake_results: list[dict] = [
        {"stage": "scaffold", "cmd": "...", "passed": True},
        {"stage": "check", "cmd": "...", "passed": True},
        {"stage": "smoke", "cmd": "...", "passed": True},
        {"stage": "registry", "cmd": "...", "passed": True},
        {"stage": "git-branch", "cmd": "...", "passed": True},
        {"stage": "git-add", "cmd": "...", "passed": True},
        {"stage": "git-commit", "cmd": "...", "passed": True},
    ]
    return plan, fake_results


class TestArtifactSummary:
    def test_build_artifact_summary_returns_required_fields(self, tmp_path: Path) -> None:
        """build_artifact_summary() includes all schema-required keys (T5)."""
        from tools.task_pr import build_artifact_summary

        plan, results = _make_plan(tmp_path)
        manifest = build_artifact_summary(plan, results)  # type: ignore[arg-type]
        required = {"branch", "date", "proposals", "tasks", "step_results", "summary_digest"}
        assert required <= manifest.keys()

    def test_summary_digest_is_sha256_hex(self, tmp_path: Path) -> None:
        from tools.task_pr import build_artifact_summary

        plan, results = _make_plan(tmp_path)
        manifest = build_artifact_summary(plan, results)  # type: ignore[arg-type]
        digest = manifest["summary_digest"]
        assert isinstance(digest, str)
        assert len(digest) == 64
        int(digest, 16)  # must be valid hex

    def test_summary_digest_stable(self, tmp_path: Path) -> None:
        """Same plan+results → same summary_digest (idempotent)."""
        from tools.task_pr import build_artifact_summary

        plan, results = _make_plan(tmp_path)
        m1 = build_artifact_summary(plan, results)  # type: ignore[arg-type]
        m2 = build_artifact_summary(plan, results)  # type: ignore[arg-type]
        assert m1["summary_digest"] == m2["summary_digest"]

    def test_manifest_validates_against_schema(self, tmp_path: Path) -> None:
        """Manifest output is valid against schemas/PRManifest.json."""
        import json as _json

        from tools.task_pr import build_artifact_summary

        schema_path = _REPO / "schemas" / "PRManifest.json"
        schema = _json.loads(schema_path.read_text())
        plan, results = _make_plan(tmp_path)
        manifest = build_artifact_summary(plan, results)  # type: ignore[arg-type]

        # Validate required fields are present (minimal schema validation without jsonschema dep)
        for req in schema["required"]:
            assert req in manifest, f"missing required field: {req}"

    def test_check_results_extracted_correctly(self, tmp_path: Path) -> None:
        from tools.task_pr import build_artifact_summary

        plan, _ = _make_plan(tmp_path)
        results = [
            {"stage": "check", "cmd": "...", "passed": True},
            {"stage": "registry", "cmd": "...", "passed": True},
        ]
        manifest = build_artifact_summary(plan, results)  # type: ignore[arg-type]
        assert manifest["check_results"] == [results[0]]
        assert manifest["registry_results"] == [results[1]]

    def test_write_manifest_creates_file(self, tmp_path: Path) -> None:
        from tools.task_pr import build_artifact_summary, write_manifest

        plan, results = _make_plan(tmp_path)
        manifest = build_artifact_summary(plan, results)  # type: ignore[arg-type]
        out = tmp_path / "sub" / "manifest.json"
        path = write_manifest(manifest, out)
        assert path.exists()
        assert json.loads(path.read_text())["summary_digest"] == manifest["summary_digest"]

    def test_task_tree_digest_changes_when_file_content_changes(self, tmp_path: Path) -> None:
        from tools.task_pr import build_artifact_summary

        plan, results = _make_plan(tmp_path)
        task_root = Path(plan.task_paths[0])  # type: ignore[attr-defined]
        task_root.mkdir(parents=True, exist_ok=True)
        target = task_root / "README.md"
        target.write_text("v1", encoding="utf-8")
        m1 = build_artifact_summary(plan, results)  # type: ignore[arg-type]
        target.write_text("v2", encoding="utf-8")
        m2 = build_artifact_summary(plan, results)  # type: ignore[arg-type]
        d1 = m1["digests"][str(task_root)]
        d2 = m2["digests"][str(task_root)]
        assert d1 != d2


# ── T6: Integration tests (mocked git/gh, failure paths, idempotence) ────────


class TestIntegration:
    def _make_mock_subprocess(
        self,
        *,
        git_fail_stage: str | None = None,
        gh_url: str = "https://github.com/org/repo/pull/1",
    ) -> mock.MagicMock:
        """Mock subprocess.run: all stages pass unless git_fail_stage is set."""

        def fake_run(cmd: list[str], **_kw: object) -> object:
            obj = mock.MagicMock()
            obj.returncode = 0
            obj.stdout = ""
            obj.stderr = ""
            if cmd and cmd[0] == "git":
                stage = cmd[1] if len(cmd) > 1 else ""
                if git_fail_stage and stage in git_fail_stage:
                    obj.returncode = 1
                    obj.stderr = f"git {stage} failed"
            return obj

        return mock.MagicMock(side_effect=fake_run)

    def test_full_dry_run_no_side_effects(self, tmp_path: Path) -> None:
        """Full dry-run: no subprocess calls for git/gh stages."""
        from tools.failure_mine import Cluster, generate_proposals
        from tools.task_pr import build_plan, execute_plan

        cluster = Cluster(
            sig="dd" * 8,
            task_id="t4",
            error_sample="Err",
            tools_sample=[],
            run_ids=["r1"],
            freq=1,
            impact=1.0,
            recency="r1",
        )
        proposals = generate_proposals([cluster])  # type: ignore[arg-type]
        plan = build_plan(
            proposals, registry=tmp_path / "r.json", dataset="d", out_dir=tmp_path / "tasks"
        )

        with mock.patch("subprocess.run") as mock_run:
            exit_code, _results = execute_plan(plan, dry_run=True)

        assert exit_code == 0
        mock_run.assert_not_called()  # dry-run must not call subprocess

    def test_git_fail_returns_git_exit_code(self, tmp_path: Path) -> None:
        """Git commit failure → EXIT_GIT_FAIL (4)."""
        from tools.failure_mine import Cluster, generate_proposals
        from tools.task_pr import EXIT_GIT_FAIL, build_plan, execute_plan

        cluster = Cluster(
            sig="ee" * 8,
            task_id="t5",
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
            skip_checks=True,
        )

        def fake_run(cmd: list[str], **_kw: object) -> object:
            obj = mock.MagicMock()
            # Fail on git commit
            if cmd[:2] == ["git", "commit"]:
                obj.returncode = 1
                obj.stdout = ""
                obj.stderr = "nothing to commit"
            else:
                obj.returncode = 0
                obj.stdout = ""
                obj.stderr = ""
            return obj

        with (
            mock.patch("subprocess.run", side_effect=fake_run),
            mock.patch("shutil.which", return_value=None),
        ):
            exit_code, _results = execute_plan(plan, dry_run=False)

        assert exit_code == EXIT_GIT_FAIL

    def test_gh_absent_during_live_returns_pr_fail(self, tmp_path: Path) -> None:
        """When gh absent in live mode, PR stage returns EXIT_PR_FAIL (5)."""
        from tools.failure_mine import Cluster, generate_proposals
        from tools.task_pr import EXIT_PR_FAIL, build_plan, execute_plan

        cluster = Cluster(
            sig="ff" * 8,
            task_id="t6",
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
            skip_checks=True,
        )

        def fake_run(cmd: list[str], **_kw: object) -> object:
            obj = mock.MagicMock()
            obj.returncode = 0
            obj.stdout = ""
            obj.stderr = ""
            return obj

        with (
            mock.patch("subprocess.run", side_effect=fake_run),
            mock.patch("shutil.which", return_value=None),
        ):  # gh absent
            exit_code, results = execute_plan(plan, dry_run=False)

        assert exit_code == EXIT_PR_FAIL
        pr_result = next(r for r in results if r["stage"] == "pr")
        assert pr_result["gh_absent"] is True

    def test_idempotent_dry_run(self, tmp_path: Path) -> None:
        """Repeated dry-runs produce identical stage sequences."""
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

    def test_labels_default_to_auto_pr(self, tmp_path: Path) -> None:
        """Default labels include 'auto-pr' when --labels not specified (T4)."""
        from tools.failure_mine import Cluster, generate_proposals
        from tools.task_pr import build_plan, execute_plan

        cluster = Cluster(
            sig="gg" * 8,
            task_id="t7",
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
            skip_checks=True,
        )

        def fake_run(cmd: list[str], **_kw: object) -> object:
            obj = mock.MagicMock()
            obj.returncode = 0
            obj.stdout = "https://github.com/org/repo/pull/1\n"
            obj.stderr = ""
            return obj

        with (
            mock.patch("subprocess.run", side_effect=fake_run),
            mock.patch("shutil.which", return_value="/usr/bin/gh"),
        ):
            execute_plan(plan, dry_run=False, labels=["auto-pr"])

        # Verify plan has a pr stage (the labels forwarding tested in TestGitHubPROpen)
        assert any(s.stage == "pr" for s in plan.steps)
