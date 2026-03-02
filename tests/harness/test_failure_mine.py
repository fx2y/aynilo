"""Tests: failure mining pipeline (C7.W4.T1-T4)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

_REPO = Path(__file__).parent.parent.parent


def _run_mine(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "tools.failure_mine", *args],
        capture_output=True,
        text=True,
        cwd=str(cwd or _REPO),
    )


# ── Fixtures ─────────────────────────────────────────────────────────────────


def _make_run(store: Path, run_id: str, rows: list[dict[str, Any]]) -> Path:
    run_dir = store / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    trace = run_dir / "trace.jsonl"
    trace.write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n",
        encoding="utf-8",
    )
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
_PASS_ROW: dict[str, Any] = {
    "task_id": "task_001",
    "task_version": "v1",
    "step": 1,
    "tool": "python",
    "status": "pass",
    "reward": 1.0,
}
_ERROR_ROW: dict[str, Any] = {
    "task_id": "task_002",
    "task_version": "v1",
    "step": 0,
    "tool": "pytest",
    "done_reason": "error",
    "error": "ModuleNotFoundError: numpy",
    "reward": 0.0,
}


# ── T1: Ingest ────────────────────────────────────────────────────────────────


class TestIngestFailures:
    def test_empty_store_returns_empty(self, tmp_path: Path) -> None:
        from tools.failure_mine import ingest_failures

        assert ingest_failures(tmp_path / "nonexistent") == []

    def test_detects_status_fail(self, tmp_path: Path) -> None:
        from tools.failure_mine import ingest_failures

        _make_run(tmp_path, "run_001", [_FAIL_ROW, _PASS_ROW])
        failures = ingest_failures(tmp_path)
        assert len(failures) == 1
        assert failures[0]["task_id"] == "task_001"

    def test_skips_pass_rows(self, tmp_path: Path) -> None:
        from tools.failure_mine import ingest_failures

        _make_run(tmp_path, "run_001", [_PASS_ROW])
        assert ingest_failures(tmp_path) == []

    def test_detects_done_reason_error(self, tmp_path: Path) -> None:
        from tools.failure_mine import ingest_failures

        _make_run(tmp_path, "run_001", [_ERROR_ROW])
        failures = ingest_failures(tmp_path)
        assert len(failures) == 1
        assert failures[0]["task_id"] == "task_002"

    def test_preserves_raw_zero_drop(self, tmp_path: Path) -> None:
        from tools.failure_mine import ingest_failures

        _make_run(tmp_path, "run_001", [_FAIL_ROW])
        failures = ingest_failures(tmp_path)
        assert failures[0]["raw"] == _FAIL_ROW

    def test_deterministic_across_runs(self, tmp_path: Path) -> None:
        from tools.failure_mine import ingest_failures

        _make_run(tmp_path, "run_001", [_FAIL_ROW])
        _make_run(tmp_path, "run_002", [_ERROR_ROW])
        f1 = ingest_failures(tmp_path)
        f2 = ingest_failures(tmp_path)
        assert [r["run_id"] for r in f1] == [r["run_id"] for r in f2]

    def test_skips_malformed_json_lines(self, tmp_path: Path) -> None:
        from tools.failure_mine import ingest_failures

        run_dir = tmp_path / "run_001"
        run_dir.mkdir()
        (run_dir / "trace.jsonl").write_text(
            '{"task_id":"t1","status":"fail","error":"e","reward":-1}\nNOT_JSON\n'
        )
        failures = ingest_failures(tmp_path)
        assert len(failures) == 1

    def test_multiple_runs_collected(self, tmp_path: Path) -> None:
        from tools.failure_mine import ingest_failures

        _make_run(tmp_path, "run_001", [_FAIL_ROW])
        _make_run(tmp_path, "run_002", [_FAIL_ROW])
        failures = ingest_failures(tmp_path)
        assert len(failures) == 2

    def test_run_id_in_record(self, tmp_path: Path) -> None:
        from tools.failure_mine import ingest_failures

        _make_run(tmp_path, "run_abc", [_FAIL_ROW])
        failures = ingest_failures(tmp_path)
        assert failures[0]["run_id"] == "run_abc"


# ── T2: Signature extraction ──────────────────────────────────────────────────


class TestExtractSignature:
    def test_returns_16_char_hex(self) -> None:
        from tools.failure_mine import extract_signature

        sig = extract_signature("task_001", "AssertionError", ["bash"])
        assert len(sig) == 16
        assert all(c in "0123456789abcdef" for c in sig)

    def test_same_inputs_same_sig(self) -> None:
        from tools.failure_mine import extract_signature

        s1 = extract_signature("task_001", "err", ["bash", "python"])
        s2 = extract_signature("task_001", "err", ["bash", "python"])
        assert s1 == s2

    def test_different_task_different_sig(self) -> None:
        from tools.failure_mine import extract_signature

        s1 = extract_signature("task_001", "err", ["bash"])
        s2 = extract_signature("task_002", "err", ["bash"])
        assert s1 != s2

    def test_error_truncated_at_500(self) -> None:
        from tools.failure_mine import extract_signature

        long_err = "x" * 1000
        s1 = extract_signature("t", long_err, [])
        s2 = extract_signature("t", "x" * 500, [])
        assert s1 == s2

    def test_tools_truncated_at_8(self) -> None:
        from tools.failure_mine import extract_signature

        tools_9 = [str(i) for i in range(9)]
        tools_8 = tools_9[:8]
        s1 = extract_signature("t", "e", tools_9)
        s2 = extract_signature("t", "e", tools_8)
        assert s1 == s2

    def test_equivalent_failures_map_to_same_sig(self, tmp_path: Path) -> None:
        from tools.failure_mine import annotate_signatures, ingest_failures

        _make_run(tmp_path, "run_001", [_FAIL_ROW])
        _make_run(tmp_path, "run_002", [_FAIL_ROW])  # identical failure
        failures = ingest_failures(tmp_path)
        annotated = annotate_signatures(failures)
        sigs = {r["sig"] for r in annotated}
        assert len(sigs) == 1  # same failure → same sig


# ── T3: Cluster ranking ───────────────────────────────────────────────────────


class TestRankClusters:
    def _make_annotated(
        self,
        task: str,
        err: str,
        tools: list[str],
        run_ids: list[str],
        reward: float = -1.0,
    ) -> list[dict[str, Any]]:
        from tools.failure_mine import extract_signature

        sig = extract_signature(task, err, tools)
        return [
            {
                "run_id": r,
                "task_id": task,
                "task_version": "v1",
                "step": 0,
                "tool": tools[0] if tools else "",
                "error": err,
                "reward": reward,
                "sig": sig,
                "tools": tools,
            }
            for r in run_ids
        ]

    def test_groups_by_sig(self) -> None:
        from tools.failure_mine import rank_clusters

        recs = self._make_annotated("t1", "err_a", ["bash"], ["r1", "r2"])
        recs += self._make_annotated("t2", "err_b", ["python"], ["r3"])
        clusters = rank_clusters(recs)
        assert len(clusters) == 2

    def test_highest_freq_first(self) -> None:
        from tools.failure_mine import rank_clusters

        recs = self._make_annotated("t1", "err_a", ["bash"], ["r1"])
        recs += self._make_annotated("t2", "err_b", ["python"], ["r2", "r3"])
        clusters = rank_clusters(recs)
        assert clusters[0].freq == 2  # t2 more frequent

    def test_stable_for_fixed_input(self) -> None:
        from tools.failure_mine import rank_clusters

        recs = self._make_annotated("t1", "err_a", ["bash"], ["r1", "r2"])
        c1 = [c.sig for c in rank_clusters(recs)]
        c2 = [c.sig for c in rank_clusters(recs)]
        assert c1 == c2

    def test_cluster_has_all_run_ids(self) -> None:
        from tools.failure_mine import rank_clusters

        recs = self._make_annotated("t1", "err_a", ["bash"], ["r1", "r2", "r3"])
        clusters = rank_clusters(recs)
        assert set(clusters[0].run_ids) == {"r1", "r2", "r3"}

    def test_empty_input_returns_empty(self) -> None:
        from tools.failure_mine import rank_clusters

        assert rank_clusters([]) == []


# ── T4: Proposal generation ───────────────────────────────────────────────────


class TestGenerateProposals:
    def _make_cluster(self, sig: str = "aabbccdd11223344") -> object:
        from tools.failure_mine import Cluster

        return Cluster(
            sig=sig,
            task_id="task_001",
            error_sample="AssertionError: expected 0 got 1",
            tools_sample=["bash", "python"],
            run_ids=["run_001"],
            freq=3,
            impact=3.0,
            recency="run_001",
        )

    def test_proposals_pass_schema(self) -> None:
        from tools.failure_mine import _PROPOSAL_SCHEMA_REQUIRED, generate_proposals

        clusters = [self._make_cluster()]
        proposals = generate_proposals(clusters)  # type: ignore[arg-type]
        assert len(proposals) == 1
        assert proposals[0].keys() >= _PROPOSAL_SCHEMA_REQUIRED

    def test_proposed_task_name_stable(self) -> None:
        from tools.failure_mine import generate_proposals

        c = self._make_cluster("aabbccdd11223344")
        p1 = generate_proposals([c])[0]  # type: ignore[arg-type]
        p2 = generate_proposals([c])[0]  # type: ignore[arg-type]
        assert p1["proposed_task_name"] == p2["proposed_task_name"]

    def test_repro_steps_include_run_id(self) -> None:
        from tools.failure_mine import generate_proposals

        p = generate_proposals([self._make_cluster()])[0]  # type: ignore[arg-type]
        assert any("run_001" in s for s in p["repro_steps"])

    def test_repro_steps_do_not_use_run_id_as_trace_digest(self) -> None:
        from tools.failure_mine import generate_proposals

        p = generate_proposals([self._make_cluster()])[0]  # type: ignore[arg-type]
        assert all("--trace run_001" not in s for s in p["repro_steps"])

    def test_anti_cheat_hints_not_empty(self) -> None:
        from tools.failure_mine import generate_proposals

        p = generate_proposals([self._make_cluster()])[0]  # type: ignore[arg-type]
        assert len(p["anti_cheat_hints"]) >= 3

    def test_scaffold_has_required_keys(self) -> None:
        from tools.failure_mine import generate_proposals

        p = generate_proposals([self._make_cluster()])[0]  # type: ignore[arg-type]
        assert {"instruction", "tests", "oracle", "metadata"} <= p["scaffold"].keys()

    def test_error_sample_truncated_at_500(self) -> None:
        from tools.failure_mine import Cluster, generate_proposals

        c = Cluster(
            sig="aa" * 8,
            task_id="t",
            error_sample="x" * 600,
            tools_sample=[],
            run_ids=["r1"],
            freq=1,
            impact=0.0,
            recency="r1",
        )
        p = generate_proposals([c])[0]  # type: ignore[arg-type]
        assert len(p["error_sample"]) <= 500

    def test_empty_clusters_returns_empty(self) -> None:
        from tools.failure_mine import generate_proposals

        assert generate_proposals([]) == []


# ── CLI integration ───────────────────────────────────────────────────────────


class TestFailureMineCLI:
    def test_dry_run_empty_store(self, tmp_path: Path) -> None:
        r = _run_mine(["--store", str(tmp_path / "runs"), "--dry-run"])
        assert r.returncode == 0
        assert "total_failures=0" in r.stdout or "No failures" in r.stderr

    def test_dry_run_with_failures(self, tmp_path: Path) -> None:
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW, _FAIL_ROW])
        r = _run_mine(["--store", str(store), "--dry-run"])
        assert r.returncode == 0
        assert "total_failures=2" in r.stdout

    def test_report_json_output(self, tmp_path: Path) -> None:
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        out = tmp_path / "report.json"
        r = _run_mine(["--store", str(store), "--out", str(out)])
        assert r.returncode == 0
        assert out.exists()
        data = json.loads(out.read_text())
        assert "clusters" in data
        assert data["total_failures"] == 1

    def test_proposals_flag_includes_proposals(self, tmp_path: Path) -> None:
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        r = _run_mine(["--store", str(store), "--proposals"])
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert isinstance(data["proposals"], list)
        assert len(data["proposals"]) >= 1

    def test_report_deterministic(self, tmp_path: Path) -> None:
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        _make_run(store, "run_002", [_ERROR_ROW])
        r1 = _run_mine(["--store", str(store)])
        r2 = _run_mine(["--store", str(store)])
        assert r1.stdout == r2.stdout
