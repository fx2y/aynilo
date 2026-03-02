"""task_pr: Auto-PR factory — mine → scaffold → check → registry → commit → PR (C7.W5.T1-T3).

Usage:
    python -m tools.task_pr --from-traces <glob> [--registry <path>] [--dataset <name>]
                            [--dry-run] [--skip-checks] [--out-dir <dir>]

Stages (T1 orchestrator):
  1. mine      — ingest traces from --from-traces store, rank clusters, generate proposals
  2. scaffold  — task new for each proposal (if not already exists)
  3. check     — task check --skip-build (pre-PR quality gate, T3)
  4. registry  — dataset add for each checked task
  5. commit    — deterministic git branch + commit (T2)
  6. pr        — gh pr create --fill (skipped in dry-run)

Dry-run: prints exact command plan; no git/PR mutations.
Hard short-circuit on first failing pre-PR check (T3).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from tools.failure_mine import (
    annotate_signatures,
    generate_proposals,
    ingest_failures,
    rank_clusters,
)

_DEFAULT_REGISTRY = Path("registry.json")
_DEFAULT_DATASET = "failure-tasks"
_DEFAULT_OUT_DIR = Path("tasks")

# Stage exit codes
EXIT_PASS = 0
EXIT_MINE_EMPTY = 1
EXIT_CHECK_FAIL = 2
EXIT_REGISTRY_FAIL = 3
EXIT_GIT_FAIL = 4
EXIT_PR_FAIL = 5


# ── Plan graph (T1: deterministic plan, shared by dry-run and live) ───────────


@dataclass
class StepPlan:
    """One step in the auto-PR plan graph."""

    stage: str
    cmd: list[str]
    description: str
    expected_paths: list[str] = field(default_factory=list)


@dataclass
class PRPlan:
    """Full deterministic plan for an auto-PR run."""

    branch: str
    steps: list[StepPlan]
    proposals: list[dict[str, Any]]
    task_paths: list[str]


def build_plan(
    proposals: list[dict[str, Any]],
    *,
    registry: Path,
    dataset: str,
    out_dir: Path,
    skip_checks: bool = False,
) -> PRPlan:
    """Build deterministic PR plan graph from proposals.

    Same proposals + args → identical plan (deterministic branch name via content hash).
    """
    task_names = [p["proposed_task_name"] for p in proposals]
    task_paths = [str(out_dir / n) for n in task_names]

    # Deterministic branch name: hash of sorted task names + date
    today = date.today().isoformat()
    name_hash = hashlib.sha256(json.dumps(sorted(task_names)).encode()).hexdigest()[:8]
    branch = f"tasks/add-{today}-{name_hash}"

    steps: list[StepPlan] = []

    # Scaffold steps
    for name in task_names:
        steps.append(
            StepPlan(
                stage="scaffold",
                cmd=[sys.executable, "-m", "tools.task_new", "--name", name, "--out", str(out_dir)],
                description=f"Scaffold task: {name}",
                expected_paths=[str(out_dir / name)],
            )
        )

    # Check steps (T3: pre-PR quality gate)
    if not skip_checks:
        for name, task_path in zip(task_names, task_paths, strict=True):
            steps.append(
                StepPlan(
                    stage="check",
                    cmd=[
                        sys.executable,
                        "-m",
                        "tools.task_check",
                        task_path,
                        "--skip-build",
                    ],
                    description=f"Pre-PR check: {name}",
                )
            )
        # Dataset smoke (T3)
        steps.append(
            StepPlan(
                stage="smoke",
                cmd=[
                    sys.executable,
                    "-m",
                    "tools.dataset_add",
                    "--registry",
                    str(registry),
                    "--task",
                    task_paths[0] if task_paths else ".",
                    "--dataset",
                    dataset,
                    "--dry-run",
                ],
                description="Dataset smoke check",
            )
        )

    # Registry steps
    for name, task_path in zip(task_names, task_paths, strict=True):
        steps.append(
            StepPlan(
                stage="registry",
                cmd=[
                    sys.executable,
                    "-m",
                    "tools.dataset_add",
                    "--registry",
                    str(registry),
                    "--task",
                    task_path,
                    "--dataset",
                    dataset,
                ],
                description=f"Registry: add {name} to {dataset}",
            )
        )

    # Git ops (T2: deterministic, non-interactive)
    steps.append(
        StepPlan(
            stage="git-branch",
            cmd=["git", "checkout", "-b", branch],
            description=f"Create branch: {branch}",
        )
    )
    add_targets = [*task_paths, str(registry)]
    steps.append(
        StepPlan(
            stage="git-add",
            cmd=["git", "add", *add_targets],
            description=f"Stage: {', '.join(add_targets)}",
        )
    )
    commit_msg = f"add tasks: {' '.join(task_names[:3])}{'...' if len(task_names) > 3 else ''}"
    steps.append(
        StepPlan(
            stage="git-commit",
            cmd=["git", "commit", "-m", commit_msg, "--no-edit"],
            description=f"Commit: {commit_msg}",
        )
    )

    # PR step (live only; always last)
    steps.append(
        StepPlan(
            stage="pr",
            cmd=["gh", "pr", "create", "--fill"],
            description="Open PR via GitHub CLI",
        )
    )

    return PRPlan(branch=branch, steps=steps, proposals=proposals, task_paths=task_paths)


# ── Execution (T1 orchestrator) ───────────────────────────────────────────────


def execute_plan(
    plan: PRPlan,
    *,
    dry_run: bool = True,
    repo_root: Path | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    """Execute plan graph; return (exit_code, step_results).

    Dry-run: print commands only, no mutations.
    Short-circuit on first hard failure (T3).
    """
    cwd = str(repo_root or Path.cwd())
    results: list[dict[str, Any]] = []

    for step in plan.steps:
        cmd_str = " ".join(step.cmd)

        if dry_run:
            print(f"[{step.stage}] {cmd_str}")
            results.append({"stage": step.stage, "cmd": cmd_str, "dry_run": True, "passed": True})
            continue

        # Live execution
        proc = subprocess.run(
            step.cmd,
            capture_output=True,
            text=True,
            cwd=cwd,
        )
        passed = proc.returncode == 0
        result: dict[str, Any] = {
            "stage": step.stage,
            "cmd": cmd_str,
            "passed": passed,
            "returncode": proc.returncode,
            "stdout": proc.stdout[-1000:],
            "stderr": proc.stderr[-1000:],
        }
        results.append(result)

        if not passed:
            exit_code = _stage_exit_code(step.stage)
            print(
                f"[task pr] FAIL stage={step.stage} rc={proc.returncode}\n{proc.stderr[-500:]}",
                file=sys.stderr,
            )
            return exit_code, results

    return EXIT_PASS, results


def _stage_exit_code(stage: str) -> int:
    mapping = {
        "check": EXIT_CHECK_FAIL,
        "smoke": EXIT_CHECK_FAIL,
        "registry": EXIT_REGISTRY_FAIL,
        "git-branch": EXIT_GIT_FAIL,
        "git-add": EXIT_GIT_FAIL,
        "git-commit": EXIT_GIT_FAIL,
        "pr": EXIT_PR_FAIL,
    }
    return mapping.get(stage, EXIT_CHECK_FAIL)


# ── Deterministic git ops helpers (T2) ───────────────────────────────────────


def git_branch_name(task_names: list[str]) -> str:
    """Stable branch name from sorted task names + today's date."""
    today = date.today().isoformat()
    name_hash = hashlib.sha256(json.dumps(sorted(task_names)).encode()).hexdigest()[:8]
    return f"tasks/add-{today}-{name_hash}"


def git_commit_message(task_names: list[str]) -> str:
    """Deterministic commit message (non-interactive, no amend)."""
    shown = task_names[:3]
    ellipsis = "..." if len(task_names) > 3 else ""
    return f"add tasks: {' '.join(shown)}{ellipsis}"


# ── CLI ───────────────────────────────────────────────────────────────────────


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="task_pr",
        description="Auto-PR factory: mine traces → scaffold → check → registry → PR.",
    )
    p.add_argument(
        "--from-traces",
        dest="store",
        default="runs",
        help="Runs store root to mine failures from (default: runs/)",
    )
    p.add_argument("--registry", default=str(_DEFAULT_REGISTRY), help="Registry JSON path")
    p.add_argument("--dataset", default=_DEFAULT_DATASET, help="Dataset name for registry")
    p.add_argument("--out-dir", default=str(_DEFAULT_OUT_DIR), help="Task scaffold output dir")
    p.add_argument("--top", type=int, default=5, help="Max candidate proposals (default: 5)")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print exact command plan; no git/PR mutations",
    )
    p.add_argument(
        "--skip-checks",
        action="store_true",
        help="Skip pre-PR quality checks (not recommended)",
    )
    p.add_argument("--out", default=None, help="Write plan+results JSON to this path")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    store_root = Path(args.store)
    registry = Path(args.registry)
    out_dir = Path(args.out_dir)

    # Stage 1: mine
    failures = ingest_failures(store_root)
    if not failures:
        print("No failures to mine. Exiting.", file=sys.stderr)
        return EXIT_MINE_EMPTY

    annotated = annotate_signatures(failures)
    clusters = rank_clusters(annotated)[: args.top]
    proposals = generate_proposals(clusters)

    if not proposals:
        print("No proposals generated. Exiting.", file=sys.stderr)
        return EXIT_MINE_EMPTY

    # Stage 2-6: build + execute plan
    plan = build_plan(
        proposals,
        registry=registry,
        dataset=args.dataset,
        out_dir=out_dir,
        skip_checks=args.skip_checks,
    )

    if args.dry_run:
        print(f"branch={plan.branch}")
        print(f"proposals={len(plan.proposals)}")
        print("--- plan ---")

    exit_code, results = execute_plan(plan, dry_run=args.dry_run)

    if args.out:
        payload = {
            "branch": plan.branch,
            "proposals": plan.proposals,
            "steps": results,
            "exit_code": exit_code,
        }
        Path(args.out).write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
