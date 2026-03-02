"""Tests: minimize_task shrink loop (C7.W4.T5)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).parent.parent.parent


def _run_minimize(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "tools.minimize_task", *args],
        capture_output=True,
        text=True,
        cwd=str(_REPO),
    )


def _make_artifacts(tmp_path: Path, files: dict[str, int]) -> Path:
    """Create artifact dir with files of given sizes (bytes)."""
    d = tmp_path / "artifacts"
    d.mkdir(parents=True, exist_ok=True)
    for name, size in files.items():
        (d / name).write_bytes(b"x" * size)
    return d


# ── oracle_fn factories ───────────────────────────────────────────────────────


def _always_fail(_: Path) -> bool:
    """Oracle: always reports failure (for testing that shrink proceeds)."""
    return True


def _always_pass(_: Path) -> bool:
    """Oracle: always reports pass (failure never reproduced)."""
    return False


def _fail_until_removed(required_file: str) -> object:
    """Oracle: fails while required_file present; passes when removed."""

    def _check(d: Path) -> bool:
        return (d / required_file).exists()

    return _check


# ── Core shrink_artifacts tests ───────────────────────────────────────────────


class TestShrinkArtifacts:
    def test_removes_unnecessary_files(self, tmp_path: Path) -> None:
        from tools.minimize_task import shrink_artifacts

        # needed.sh = required for failure (removing it stops the failure)
        # extra.txt = unnecessary (removing it doesn't affect the failure)
        d = _make_artifacts(tmp_path, {"needed.sh": 100, "extra.txt": 50})
        # oracle fires (True) while needed.sh present; passes (False) when needed.sh gone
        oracle = _fail_until_removed("needed.sh")  # type: ignore[arg-type]
        remaining, _steps = shrink_artifacts(d, oracle)  # type: ignore[arg-type]
        # extra.txt should be removed (unnecessary for failure reproduction)
        names = {f.name for f in remaining}
        assert "extra.txt" not in names

    def test_restores_required_files(self, tmp_path: Path) -> None:
        from tools.minimize_task import shrink_artifacts

        d = _make_artifacts(tmp_path, {"required.sh": 50, "extra.txt": 100})

        # oracle fires while required.sh present; pass when required.sh gone
        oracle = _fail_until_removed("required.sh")  # type: ignore[arg-type]
        remaining, _steps = shrink_artifacts(d, oracle)  # type: ignore[arg-type]
        names = {f.name for f in remaining}
        assert "required.sh" in names

    def test_dry_run_no_mutations(self, tmp_path: Path) -> None:
        from tools.minimize_task import shrink_artifacts

        d = _make_artifacts(tmp_path, {"a.txt": 100, "b.txt": 50})
        before = {f.name for f in d.iterdir() if f.is_file()}
        shrink_artifacts(d, _always_fail, dry_run=True)
        after = {f.name for f in d.iterdir() if f.is_file()}
        assert before == after

    def test_shrink_trace_written(self, tmp_path: Path) -> None:
        from tools.minimize_task import shrink_artifacts

        d = _make_artifacts(tmp_path, {"a.txt": 100})
        shrink_artifacts(d, _always_fail)
        trace_file = d / "_shrink_trace.json"
        assert trace_file.exists()
        data = json.loads(trace_file.read_text())
        assert "steps" in data

    def test_oracle_never_fails_returns_empty_trace(self, tmp_path: Path) -> None:
        from tools.minimize_task import shrink_artifacts

        d = _make_artifacts(tmp_path, {"a.txt": 100})
        # oracle always passes → pre-flight fails → empty trace
        _remaining, steps = shrink_artifacts(d, _always_pass)
        assert steps == []

    def test_largest_file_removed_first(self, tmp_path: Path) -> None:
        from tools.minimize_task import shrink_artifacts

        d = _make_artifacts(tmp_path, {"small.txt": 10, "large.bin": 1000})
        removed_order: list[str] = []

        def oracle(dd: Path) -> bool:
            # record removal order
            names_now = {f.name for f in dd.iterdir() if f.is_file()}
            # largest was there before
            if "large.bin" not in names_now and "large.bin" not in removed_order:
                removed_order.append("large.bin")
            if "small.txt" not in names_now and "small.txt" not in removed_order:
                removed_order.append("small.txt")
            return True  # always fails → all files removed

        shrink_artifacts(d, oracle)
        if removed_order:
            assert removed_order[0] == "large.bin"

    def test_max_iters_respected(self, tmp_path: Path) -> None:
        from tools.minimize_task import shrink_artifacts

        d = _make_artifacts(tmp_path, {f"f{i}.txt": 10 for i in range(10)})
        _, steps = shrink_artifacts(d, _always_fail, max_iters=3)
        assert len(steps) <= 3

    def test_deterministic_across_calls(self, tmp_path: Path) -> None:
        from tools.minimize_task import shrink_artifacts

        d1 = _make_artifacts(tmp_path / "a", {"x.txt": 50, "y.txt": 100})
        d2 = _make_artifacts(tmp_path / "b", {"x.txt": 50, "y.txt": 100})
        _, steps1 = shrink_artifacts(d1, _always_fail, dry_run=True)
        _, steps2 = shrink_artifacts(d2, _always_fail, dry_run=True)
        removals1 = [s["removed"] for s in steps1]
        removals2 = [s["removed"] for s in steps2]
        assert removals1 == removals2

    def test_minimized_set_still_triggers_oracle(self, tmp_path: Path) -> None:
        from tools.minimize_task import shrink_artifacts

        d = _make_artifacts(tmp_path, {"required.sh": 200, "optional.log": 100})

        # oracle fires while required.sh present; needed.sh is what we need to keep
        oracle = _fail_until_removed("required.sh")  # type: ignore[arg-type]

        _remaining, _ = shrink_artifacts(d, oracle)  # type: ignore[arg-type]
        # After minimization, oracle should still fire on remaining set
        assert oracle(d)


# ── Exit code tests ───────────────────────────────────────────────────────────


class TestMinimizeTaskExitCodes:
    def test_missing_artifacts_dir_exits_error(self, tmp_path: Path) -> None:
        r = _run_minimize(
            [
                "--trace",
                "fakedigest",
                "--ex",
                "ex1",
                "--artifacts",
                str(tmp_path / "nonexistent"),
            ]
        )
        assert r.returncode == 3  # EXIT_ERROR

    def test_dry_run_accepted(self, tmp_path: Path) -> None:
        d = _make_artifacts(tmp_path, {"a.txt": 10})
        # repro will fail (no real shard) → EXIT_NEVER_FAILED or similar non-zero
        r = _run_minimize(
            [
                "--trace",
                "fakedigest",
                "--ex",
                "ex1",
                "--artifacts",
                str(d),
                "--dry-run",
            ]
        )
        # Script runs without crash; oracle returns "no failure" → EXIT_NEVER_FAILED (2)
        assert r.returncode in (0, 1, 2)
