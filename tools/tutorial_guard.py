#!/usr/bin/env python3
"""Validate and execute spec-0 tutorial SQLite recipes deterministically.

Primary goals:
- Static coherence checks (section recipe_ids vs recipe table).
- Fail on non-hermetic hardcoded historical artifacts.
- Ensure mandatory live C5 eval branch exists and is fail-closed.
- Optionally execute shell/python recipes in order with per-recipe logs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Final

EXEC_KINDS: Final[frozenset[str]] = frozenset({"shell", "python"})
LIVE_VAR_PREFIXES: Final[tuple[str, ...]] = ("C5_LIVE_", "C6_LIVE_")
HISTORICAL_RUN_RE: Final[re.Pattern[str]] = re.compile(r"eval_reports/ci_tutorial_\d{6,}/")
HISTORICAL_FLYWHEEL_DATE_RE: Final[re.Pattern[str]] = re.compile(
    r"flywheel_daily/\d{4}-\d{2}-\d{2}/"
)
REQUIRED_ENV_RE: Final[re.Pattern[str]] = re.compile(r"\$\{([A-Z0-9_]+):\?")


@dataclass(frozen=True)
class SectionRow:
    id: str
    ord: float
    recipe_ids: str


@dataclass(frozen=True)
class RecipeRow:
    id: str
    section_id: str
    ord: float
    kind: str
    title: str
    body: str


@dataclass(frozen=True)
class ExecRecord:
    recipe_id: str
    section_id: str
    kind: str
    status: str
    exit_code: int
    duration_s: float
    log_path: str
    note: str


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _split_recipe_ids(raw: str) -> list[str]:
    return [token.strip() for token in raw.split(",") if token.strip()]


def load_sections(conn: sqlite3.Connection) -> list[SectionRow]:
    rows = conn.execute("select id, ord, recipe_ids from section order by ord, id").fetchall()
    return [
        SectionRow(
            id=str(row["id"]),
            ord=float(row["ord"]),
            recipe_ids=str(row["recipe_ids"]),
        )
        for row in rows
    ]


def load_recipes(conn: sqlite3.Connection) -> list[RecipeRow]:
    rows = conn.execute(
        """
        select id, section_id, ord, kind, title, body
        from recipe
        order by section_id, ord, id
        """
    ).fetchall()
    return [
        RecipeRow(
            id=str(row["id"]),
            section_id=str(row["section_id"]),
            ord=float(row["ord"]),
            kind=str(row["kind"]),
            title=str(row["title"]),
            body=str(row["body"]),
        )
        for row in rows
    ]


def load_recipes_in_run_order(conn: sqlite3.Connection) -> list[RecipeRow]:
    rows = conn.execute(
        """
        select r.id, r.section_id, r.ord, r.kind, r.title, r.body
        from section s
        join recipe r on r.section_id = s.id
        order by s.ord, r.ord, r.id
        """
    ).fetchall()
    return [
        RecipeRow(
            id=str(row["id"]),
            section_id=str(row["section_id"]),
            ord=float(row["ord"]),
            kind=str(row["kind"]),
            title=str(row["title"]),
            body=str(row["body"]),
        )
        for row in rows
    ]


def check_section_recipe_coherence(
    sections: list[SectionRow], recipes: list[RecipeRow]
) -> list[str]:
    errors: list[str] = []
    recipes_by_section: dict[str, list[str]] = {}
    for recipe in recipes:
        recipes_by_section.setdefault(recipe.section_id, []).append(recipe.id)

    for section in sections:
        declared = _split_recipe_ids(section.recipe_ids)
        actual = recipes_by_section.get(section.id, [])
        if declared != actual:
            errors.append(
                f"section {section.id}: recipe_ids mismatch declared={declared} actual={actual}"
            )
    return errors


def check_flywheel_hermetic_recipes(recipes: list[RecipeRow]) -> list[str]:
    """Reject recipes with hardcoded flywheel_daily dates (C7.W8.T3 drift control).

    Recipes must use $DATE or $(date +%F), never hardcoded YYYY-MM-DD paths.
    """
    errors: list[str] = []
    for recipe in recipes:
        if HISTORICAL_FLYWHEEL_DATE_RE.search(recipe.body):
            errors.append(
                f"{recipe.id}: hardcoded date in flywheel_daily path; use $DATE or $(date +%%F)"
            )
    return errors


def check_non_hermetic_recipes(recipes: list[RecipeRow]) -> list[str]:
    errors: list[str] = []
    for recipe in recipes:
        body = recipe.body
        if HISTORICAL_RUN_RE.search(body):
            errors.append(f"{recipe.id}: hardcoded historical run id in eval_reports path")
        if (
            "make gate-local" in body
            and "NEW=eval_reports/" in body
            and "$RUN" not in body
            and "${RUN}" not in body
        ):
            errors.append(f"{recipe.id}: gate-local NEW path must be bound to RUN variable")
        for line in body.splitlines():
            if (
                "test_local_provider.py::test_local_create_exec_echo" in line
                and "test_provider_parity.py::test_provider_parity" in line
            ):
                errors.append(
                    f"{recipe.id}: local live smoke and provider parity must run in separate pytest invocations"
                )
    return errors


def check_live_c5_recipe_contract(recipes: list[RecipeRow]) -> list[str]:
    errors: list[str] = []
    live_candidates = [
        recipe
        for recipe in recipes
        if "ci/run_eval.sh" in recipe.body
        and "--dry-run" not in recipe.body
        and "--base-url" in recipe.body
        and "--n" in recipe.body
        and "--max-tokens" in recipe.body
    ]
    if not live_candidates:
        errors.append(
            "missing mandatory live C5 recipe: run_eval.sh without --dry-run plus --base-url/--n/--max-tokens"
        )
        return errors

    for recipe in live_candidates:
        required_vars = set(REQUIRED_ENV_RE.findall(recipe.body))
        needed = {"C5_LIVE_MODEL", "C5_LIVE_BASE_URL", "C5_LIVE_API_KEY"}
        missing_contract = sorted(needed - required_vars)
        if missing_contract:
            errors.append(
                f"{recipe.id}: live recipe must fail-close on {missing_contract} via ${{VAR:?}} guards"
            )
    return errors


def required_env_vars(recipe: RecipeRow) -> list[str]:
    return sorted(set(REQUIRED_ENV_RE.findall(recipe.body)))


def execute_recipes(
    recipes: list[RecipeRow],
    *,
    repo_root: Path,
    log_dir: Path,
    require_live: bool,
) -> tuple[list[ExecRecord], int]:
    log_dir.mkdir(parents=True, exist_ok=True)
    records: list[ExecRecord] = []
    failures = 0

    for idx, recipe in enumerate(recipes, start=1):
        if recipe.kind not in EXEC_KINDS:
            continue

        log_path = log_dir / f"{idx:03d}_{recipe.id.replace('.', '_')}.log"
        req_vars = required_env_vars(recipe)
        live_req_vars = [
            name
            for name in req_vars
            if any(name.startswith(prefix) for prefix in LIVE_VAR_PREFIXES)
        ]
        missing_live = [name for name in live_req_vars if not os.getenv(name)]

        if missing_live:
            note = f"missing live env vars: {', '.join(missing_live)}"
            if require_live:
                failures += 1
                log_path.write_text(note + "\n", encoding="utf-8")
                records.append(
                    ExecRecord(
                        recipe_id=recipe.id,
                        section_id=recipe.section_id,
                        kind=recipe.kind,
                        status="failed",
                        exit_code=2,
                        duration_s=0.0,
                        log_path=str(log_path),
                        note=note,
                    )
                )
                continue

            log_path.write_text("SKIPPED: " + note + "\n", encoding="utf-8")
            records.append(
                ExecRecord(
                    recipe_id=recipe.id,
                    section_id=recipe.section_id,
                    kind=recipe.kind,
                    status="skipped",
                    exit_code=0,
                    duration_s=0.0,
                    log_path=str(log_path),
                    note=note,
                )
            )
            continue

        started = time.monotonic()
        proc = subprocess.run(
            ["bash", "-lc", recipe.body],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
        )
        duration_s = round(time.monotonic() - started, 3)

        log_text = (
            f"recipe_id={recipe.id}\n"
            f"section_id={recipe.section_id}\n"
            f"kind={recipe.kind}\n"
            f"title={recipe.title}\n"
            f"exit_code={proc.returncode}\n"
            f"duration_s={duration_s}\n"
            "--- stdout ---\n"
            f"{proc.stdout}\n"
            "--- stderr ---\n"
            f"{proc.stderr}\n"
        )
        log_path.write_text(log_text, encoding="utf-8")

        status = "passed" if proc.returncode == 0 else "failed"
        if proc.returncode != 0:
            failures += 1

        records.append(
            ExecRecord(
                recipe_id=recipe.id,
                section_id=recipe.section_id,
                kind=recipe.kind,
                status=status,
                exit_code=int(proc.returncode),
                duration_s=duration_s,
                log_path=str(log_path),
                note="",
            )
        )

    return records, failures


def build_summary(
    db_path: Path,
    check_errors: list[str],
    records: list[ExecRecord],
    *,
    require_live: bool,
) -> dict[str, object]:
    passed = sum(1 for rec in records if rec.status == "passed")
    failed = sum(1 for rec in records if rec.status == "failed")
    skipped = sum(1 for rec in records if rec.status == "skipped")
    return {
        "db": str(db_path),
        "checked_at": int(time.time()),
        "require_live": require_live,
        "checks": {
            "passed": len(check_errors) == 0,
            "errors": check_errors,
        },
        "execution": {
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "total": len(records),
            "records": [rec.__dict__ for rec in records],
        },
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Tutorial SQLite coherence checker + runner")
    parser.add_argument(
        "--db",
        type=Path,
        default=Path("spec-0/03-tutorial.sqlite"),
        help="Path to tutorial sqlite",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Execute shell/python recipes in section order",
    )
    parser.add_argument(
        "--require-live",
        action="store_true",
        help="Fail if live recipe env vars (C5/C6) are missing during execute",
    )
    parser.add_argument(
        "--only-id",
        action="append",
        default=[],
        help="Execute only this recipe id (repeatable)",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=Path(".tmp/tutorial_guard"),
        help="Directory for per-recipe logs",
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=Path(".tmp/tutorial_guard/summary.json"),
        help="Summary JSON output path",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    db_path: Path = args.db.resolve()
    repo_root = Path(__file__).resolve().parent.parent

    if not db_path.exists():
        print(f"ERROR: sqlite not found: {db_path}", file=sys.stderr)
        return 2

    with _connect(db_path) as conn:
        sections = load_sections(conn)
        recipes_all = load_recipes(conn)
        run_order = load_recipes_in_run_order(conn)

    check_errors = [
        *check_section_recipe_coherence(sections, recipes_all),
        *check_non_hermetic_recipes(recipes_all),
        *check_flywheel_hermetic_recipes(recipes_all),
        *check_live_c5_recipe_contract(recipes_all),
    ]

    if check_errors:
        for err in check_errors:
            print(f"CHECK FAIL: {err}", file=sys.stderr)

    records: list[ExecRecord] = []
    exec_failures = 0
    if args.execute:
        if args.only_id:
            allow = set(str(item) for item in args.only_id)
            run_order = [recipe for recipe in run_order if recipe.id in allow]
        records, exec_failures = execute_recipes(
            run_order,
            repo_root=repo_root,
            log_dir=args.log_dir,
            require_live=bool(args.require_live),
        )
        for rec in records:
            print(
                f"{rec.status.upper():7s} {rec.recipe_id} "
                f"(section={rec.section_id} exit={rec.exit_code} t={rec.duration_s}s)"
            )
            if rec.note:
                print(f"         note: {rec.note}")

    args.summary.parent.mkdir(parents=True, exist_ok=True)
    summary = build_summary(
        db_path,
        check_errors,
        records,
        require_live=bool(args.require_live),
    )
    args.summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY: {args.summary}")

    if check_errors:
        return 1
    if args.execute and exec_failures > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
