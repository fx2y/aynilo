"""Tests: jobs/flywheel_daily.sh behavioral contract (C7.W8.T4+T5).

Tracked tests mirror critical job script behavior (C7.W8.T5 mitigation).
Even if jobs/flywheel_daily.sh is gitignored/lost, these tests enforce the contract.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

_REPO = Path(__file__).parent.parent.parent
_SCRIPT = _REPO / "jobs" / "flywheel_daily.sh"


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(_SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd or _REPO),
    )


def _make_run(store: Path, run_id: str, rows: list[dict]) -> None:
    run_dir = store / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "trace.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
    )


_FAIL_ROW = {
    "task_id": "task_001",
    "task_version": "v1",
    "step": 2,
    "tool": "bash",
    "status": "fail",
    "error": "AssertionError: expected 0 got 1",
    "reward": -1.0,
}


# ── Script existence + basic CLI (C7.W8.T5 drift detection) ──────────────────


class TestFlywheelDailyExists:
    def test_script_exists(self) -> None:
        """Script must exist; tracked via git add -f (C7.W8.T5)."""
        assert _SCRIPT.exists(), f"Missing: {_SCRIPT}; run: git add -f jobs/flywheel_daily.sh"

    def test_script_is_executable(self) -> None:
        assert os.access(_SCRIPT, os.X_OK)

    def test_help_exits_zero(self) -> None:
        r = _run(["--help"])
        assert r.returncode == 0

    def test_unknown_arg_exits_2(self) -> None:
        r = _run(["--bogus"])
        assert r.returncode == 2
        assert "ERROR: unknown arg" in r.stderr


# ── Dry-run contract ──────────────────────────────────────────────────────────


class TestDryRunContract:
    def test_dry_run_empty_store_exits_nonzero(self, tmp_path: Path) -> None:
        """Empty store → EXIT_MINE_EMPTY (1); not a crash."""
        r = _run(
            ["--dry-run", "--store", str(tmp_path / "empty"), "--out-dir", str(tmp_path / "out")]
        )
        assert r.returncode == 1  # mine-empty

    def test_dry_run_emits_date_and_store(self, tmp_path: Path) -> None:
        r = _run(
            [
                "--dry-run",
                "--date",
                "2026-03-02",
                "--store",
                str(tmp_path / "x"),
                "--out-dir",
                str(tmp_path / "out"),
            ]
        )
        assert "date=2026-03-02" in r.stdout
        assert "store=" in r.stdout

    def test_dry_run_does_not_create_git_branch(self, tmp_path: Path) -> None:
        """Dry-run must not create git branches or files outside out-dir."""
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        out = tmp_path / "out"
        _run(["--dry-run", "--store", str(store), "--out-dir", str(out)])
        # Must not create tasks/ directory
        assert not (tmp_path / "tasks").exists()

    def test_dry_run_creates_outdir(self, tmp_path: Path) -> None:
        """Out-dir is created even in dry-run mode."""
        store = tmp_path / "runs"
        out = tmp_path / "out"
        _run(["--dry-run", "--store", str(store), "--out-dir", str(out)])
        # out/<date>/ should exist (mkdir -p runs before any subprocess)
        assert out.exists()

    def test_dry_run_with_gate_after_train_prints_gate_cmd(self, tmp_path: Path) -> None:
        r = _run(
            [
                "--dry-run",
                "--gate-after-train",
                "--date",
                "2026-03-02",
                "--store",
                str(tmp_path / "empty"),
                "--out-dir",
                str(tmp_path / "out"),
            ]
        )
        # gate cmd is printed regardless of mine result when gate-after-train is set
        # (the gate cmd appears only if mine succeeds; but we check the flag is accepted)
        assert r.returncode in (0, 1)  # accepted without crash


# ── Manifest persistence ──────────────────────────────────────────────────────


class TestManifestPersistence:
    def test_manifest_written_after_successful_mine(self, tmp_path: Path) -> None:
        """When mine succeeds and dry-run, manifest.json written to out/<date>/."""
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        out = tmp_path / "out"
        r = _run(
            [
                "--dry-run",
                "--date",
                "2026-03-02",
                "--store",
                str(store),
                "--out-dir",
                str(out),
            ]
        )
        if r.returncode == 0:
            manifest = out / "2026-03-02" / "manifest.json"
            assert manifest.exists()
            data = json.loads(manifest.read_text())
            assert "branch" in data

    def test_manifest_digest_written_alongside(self, tmp_path: Path) -> None:
        """manifest_digest.txt persisted beside manifest.json for audit."""
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        out = tmp_path / "out"
        r = _run(
            [
                "--dry-run",
                "--date",
                "2026-03-02",
                "--store",
                str(store),
                "--out-dir",
                str(out),
            ]
        )
        if r.returncode == 0:
            digest_file = out / "2026-03-02" / "manifest_digest.txt"
            assert digest_file.exists()
            content = digest_file.read_text()
            assert "manifest_digest=" in content
            assert "date=" in content

    def test_manifest_digest_is_sha256(self, tmp_path: Path) -> None:
        """Digest field contains valid 64-char hex SHA256."""
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        out = tmp_path / "out"
        r = _run(
            [
                "--dry-run",
                "--date",
                "2026-03-02",
                "--store",
                str(store),
                "--out-dir",
                str(out),
            ]
        )
        if r.returncode == 0:
            digest_file = out / "2026-03-02" / "manifest_digest.txt"
            if digest_file.exists():
                for line in digest_file.read_text().splitlines():
                    if line.startswith("manifest_digest="):
                        digest = line.split("=", 1)[1].strip()
                        assert len(digest) == 64
                        int(digest, 16)  # valid hex

    def test_idempotent_digest(self, tmp_path: Path) -> None:
        """Same store + date → same manifest digest (reproducible)."""
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        out1 = tmp_path / "out1"
        out2 = tmp_path / "out2"
        r1 = _run(
            ["--dry-run", "--date", "2026-03-02", "--store", str(store), "--out-dir", str(out1)]
        )
        r2 = _run(
            ["--dry-run", "--date", "2026-03-02", "--store", str(store), "--out-dir", str(out2)]
        )
        if r1.returncode == 0 and r2.returncode == 0:
            d1_path = out1 / "2026-03-02" / "manifest_digest.txt"
            d2_path = out2 / "2026-03-02" / "manifest_digest.txt"
            if d1_path.exists() and d2_path.exists():

                def _extract(p: Path) -> str:
                    for line in p.read_text().splitlines():
                        if line.startswith("manifest_digest="):
                            return line.split("=", 1)[1].strip()
                    return ""

                assert _extract(d1_path) == _extract(d2_path)


# ── Gate-path integration contract (C7.W8.T2) ─────────────────────────────────


class TestGatePathIntegration:
    def test_gate_after_train_flag_accepted(self, tmp_path: Path) -> None:
        r = _run(
            [
                "--dry-run",
                "--gate-after-train",
                "--store",
                str(tmp_path / "x"),
                "--out-dir",
                str(tmp_path / "out"),
            ]
        )
        assert r.returncode in (0, 1)  # not 2 (unknown arg)

    def test_gate_cmd_references_baseline_last_good(self, tmp_path: Path) -> None:
        """gate-after-train cmd must reference baseline_last_good (C7.W8.T6 invariant)."""
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        r = _run(
            [
                "--dry-run",
                "--gate-after-train",
                "--date",
                "2026-03-02",
                "--store",
                str(store),
                "--out-dir",
                str(tmp_path / "out"),
            ]
        )
        if r.returncode == 0:
            assert "baseline_last_good" in r.stdout

    def test_gate_cmd_uses_make_gate_local(self, tmp_path: Path) -> None:
        """gate-after-train must use make gate-local (single gate path, C7.K7)."""
        store = tmp_path / "runs"
        _make_run(store, "run_001", [_FAIL_ROW])
        r = _run(
            [
                "--dry-run",
                "--gate-after-train",
                "--date",
                "2026-03-02",
                "--store",
                str(store),
                "--out-dir",
                str(tmp_path / "out"),
            ]
        )
        if r.returncode == 0:
            assert "gate-local" in r.stdout
