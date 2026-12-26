"""Tests for tools/tutorial_guard.py coherence and live-contract enforcement."""

from __future__ import annotations

import sqlite3
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parent.parent.parent / "tools" / "tutorial_guard.py"
DB = Path(__file__).parent.parent.parent / "spec-0" / "03-tutorial.sqlite"


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", "run", "python", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd else None,
    )


def _seed_fixture_db(dst: Path) -> None:
    """Create a deterministic tutorial SQLite fixture when scratchpad DB is absent."""
    with sqlite3.connect(str(dst)) as conn:
        conn.execute(
            """
            CREATE TABLE section (
                id TEXT PRIMARY KEY,
                ord REAL NOT NULL,
                recipe_ids TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE recipe (
                id TEXT PRIMARY KEY,
                section_id TEXT NOT NULL,
                ord REAL NOT NULL,
                kind TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL
            )
            """
        )
        conn.executemany(
            "INSERT INTO section (id, ord, recipe_ids) VALUES (?, ?, ?)",
            [
                ("S70", 70.0, "R70.3"),
                ("S90", 90.0, "R90.1,R90.2,R90.3,R90.4,R90.5,R90.6"),
                ("S100", 100.0, "R100.2"),
            ],
        )
        conn.executemany(
            "INSERT INTO recipe (id, section_id, ord, kind, title, body) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    "R70.3",
                    "S70",
                    3.0,
                    "shell",
                    "Local smoke and parity",
                    "uv run pytest -ra tests/runtime/test_local_provider.py"
                    "::test_local_create_exec_echo\n"
                    "uv run pytest -ra tests/runtime/test_provider_parity.py"
                    "::test_provider_parity",
                ),
                (
                    "R90.1",
                    "S90",
                    1.0,
                    "shell",
                    "Bootstrap",
                    "bash jobs/bootstrap_c5.sh --dry-run",
                ),
                ("R90.2", "S90", 2.0, "shell", "RL run", "bash jobs/rl_run.sh --dry-run"),
                ("R90.3", "S90", 3.0, "shell", "RL split", "bash jobs/rl_split.sh --dry-run"),
                (
                    "R90.4",
                    "S90",
                    4.0,
                    "shell",
                    "Triage",
                    "bash jobs/divergence_triage.sh --dry-run",
                ),
                (
                    "R90.5",
                    "S90",
                    5.0,
                    "shell",
                    "Dry eval",
                    "bash ci/run_eval.sh --model dummy --dry-run",
                ),
                (
                    "R90.6",
                    "S90",
                    6.0,
                    "shell",
                    "Live C5 eval",
                    ': "${C5_LIVE_MODEL:?}"; : "${C5_LIVE_BASE_URL:?}"; '
                    ': "${C5_LIVE_API_KEY:?}"\n'
                    'bash ci/run_eval.sh --model "$C5_LIVE_MODEL" '
                    '--base-url "$C5_LIVE_BASE_URL" '
                    "--n 5 --max-tokens 128",
                ),
                (
                    "R100.2",
                    "S100",
                    2.0,
                    "shell",
                    "Hermetic gate",
                    'RUN="ci_gate_$(date +%s)"\n'
                    'bash ci/run_eval.sh --model dummy --run-id "$RUN" --step pr --dry-run\n'
                    'make gate-local NEW="eval_reports/${RUN}/pr.json" '
                    "BASE=ci/baseline_last_good.json OUT=.tmp/gate_local_diff.json",
                ),
            ],
        )


def _copy_db(src: Path, dst: Path) -> None:
    if not src.exists():
        _seed_fixture_db(dst)
        return
    src_conn = sqlite3.connect(str(src))
    dst_conn = sqlite3.connect(str(dst))
    with src_conn, dst_conn:
        src_conn.backup(dst_conn)
    src_conn.close()
    dst_conn.close()


def _source_db(tmp_path: Path) -> Path:
    if DB.exists():
        return DB
    db_path = tmp_path / "fixture-tutorial.sqlite"
    _seed_fixture_db(db_path)
    return db_path


class TestTutorialGuard:
    def test_check_passes_current_db(self, tmp_path: Path) -> None:
        summary = tmp_path / "summary.json"
        r = _run(["--db", str(_source_db(tmp_path)), "--summary", str(summary)])
        assert r.returncode == 0, r.stderr
        assert summary.exists()

    def test_fails_hardcoded_historical_run_id(self, tmp_path: Path) -> None:
        db_copy = tmp_path / "tutorial.sqlite"
        _copy_db(DB, db_copy)
        with sqlite3.connect(str(db_copy)) as conn:
            conn.execute(
                "update recipe set body=? where id='R100.2'",
                (
                    "make gate-local NEW=eval_reports/ci_tutorial_1772342919/pr.json "
                    "BASE=ci/baseline_last_good.json OUT=.tmp/gate_local_diff.json",
                ),
            )

        r = _run(["--db", str(db_copy), "--summary", str(tmp_path / "summary.json")])
        assert r.returncode == 1
        assert "hardcoded historical run id" in r.stderr

    def test_fails_when_live_recipe_missing(self, tmp_path: Path) -> None:
        db_copy = tmp_path / "tutorial.sqlite"
        _copy_db(DB, db_copy)
        with sqlite3.connect(str(db_copy)) as conn:
            conn.execute("delete from recipe where id='R90.6'")
            conn.execute(
                "update section set recipe_ids='R90.1,R90.2,R90.3,R90.4,R90.5' where id='S90'"
            )

        r = _run(["--db", str(db_copy), "--summary", str(tmp_path / "summary.json")])
        assert r.returncode == 1
        assert "missing mandatory live C5 recipe" in r.stderr

    def test_fails_when_local_smoke_and_parity_share_one_pytest_line(self, tmp_path: Path) -> None:
        db_copy = tmp_path / "tutorial.sqlite"
        _copy_db(DB, db_copy)
        with sqlite3.connect(str(db_copy)) as conn:
            conn.execute(
                "update recipe set body=? where id='R70.3'",
                (
                    "uv run pytest -ra "
                    "tests/runtime/test_local_provider.py::test_local_create_exec_echo "
                    "tests/runtime/test_provider_parity.py::test_provider_parity",
                ),
            )

        r = _run(["--db", str(db_copy), "--summary", str(tmp_path / "summary.json")])
        assert r.returncode == 1
        assert "must run in separate pytest invocations" in r.stderr

    def test_require_live_fails_without_live_env(self, tmp_path: Path) -> None:
        summary = tmp_path / "summary.json"
        r = _run(
            [
                "--db",
                str(_source_db(tmp_path)),
                "--execute",
                "--require-live",
                "--only-id",
                "R90.6",
                "--summary",
                str(summary),
            ],
            cwd=Path(__file__).parent.parent.parent,
        )
        assert r.returncode == 1
        assert "missing live env vars" in r.stdout
        assert summary.exists()

    def test_require_live_fails_without_c6_live_env(self, tmp_path: Path) -> None:
        db_copy = tmp_path / "tutorial.sqlite"
        _copy_db(DB, db_copy)
        with sqlite3.connect(str(db_copy)) as conn:
            conn.execute(
                "update recipe set body=? where id='R90.6'",
                (': "${C6_LIVE_RUNS_API:?}"; echo live',),
            )

        summary = tmp_path / "summary.json"
        r = _run(
            [
                "--db",
                str(db_copy),
                "--execute",
                "--require-live",
                "--only-id",
                "R90.6",
                "--summary",
                str(summary),
            ],
            cwd=Path(__file__).parent.parent.parent,
        )
        assert r.returncode == 1
        assert "C6_LIVE_RUNS_API" in r.stdout
        assert summary.exists()

    def test_fails_hardcoded_flywheel_date(self, tmp_path: Path) -> None:
        """C7.W8.T3: tutorial_guard rejects hardcoded flywheel_daily dates."""
        db_copy = tmp_path / "tutorial.sqlite"
        _copy_db(DB, db_copy)
        with sqlite3.connect(str(db_copy)) as conn:
            # Inject hardcoded flywheel date into first recipe
            conn.execute(
                "UPDATE recipe SET body=? WHERE id='R100.2'",
                ("bash artifacts/flywheel_daily/2026-03-02/manifest.json",),
            )

        r = _run(["--db", str(db_copy), "--summary", str(tmp_path / "summary.json")])
        assert r.returncode == 1
        assert "hardcoded date" in r.stderr
