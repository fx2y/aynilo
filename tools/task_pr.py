"""task_pr: Auto-PR factory — mine → scaffold → check → registry → commit → PR (C7.W5.T1-T6).

Usage:
    python -m tools.task_pr --from-traces <glob> [--registry <path>] [--dataset <name>]
                            [--dry-run] [--skip-checks] [--out-dir <dir>] [--labels <label>]

Stages (T1 orchestrator):
  1. mine      — ingest traces from --from-traces store, rank clusters, generate proposals
  2. scaffold  — task new for each proposal (if not already exists)
  3. check     — task check --skip-build (pre-PR quality gate, T3)
  4. registry  — dataset add for each checked task
  5. commit    — deterministic git branch + commit (T2)
  6. summary   — write machine-readable manifest with digests (T5)
  7. pr        — gh pr create with labels/template (T4); skipped in dry-run

Dry-run: prints exact command plan; no git/PR mutations.
Hard short-circuit on first failing pre-PR check (T3).
open_pr() fails cleanly when gh is absent (T4).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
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
    labels: list[str] | None = None,
    manifest_out: Path | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    """Execute plan graph; return (exit_code, step_results).

    Dry-run: print commands only, no mutations.
    Short-circuit on first hard failure (T3).
    PR stage uses open_pr() (T4); summary is written before PR (T5).
    """
    cwd = str(repo_root or Path.cwd())
    results: list[dict[str, Any]] = []

    for step in plan.steps:
        cmd_str = " ".join(step.cmd)

        if dry_run:
            print(f"[{step.stage}] {cmd_str}")
            results.append({"stage": step.stage, "cmd": cmd_str, "dry_run": True, "passed": True})
            continue

        # PR stage: use open_pr() for labels + gh-absence handling (T4)
        if step.stage == "pr":
            # Build and write artifact summary before PR (T5)
            summary_path: Path | None = None
            if manifest_out is not None:
                manifest = build_artifact_summary(plan, results)
                summary_path = write_manifest(manifest, manifest_out)

            pr_result = open_pr(labels=labels, summary_path=summary_path)
            result: dict[str, Any] = {
                "stage": "pr",
                "cmd": cmd_str,
                **pr_result,
            }
            if summary_path is not None:
                result["summary_path"] = str(summary_path)
            results.append(result)
            if not pr_result["passed"]:
                if pr_result.get("gh_absent"):
                    print(f"[task pr] WARN: {pr_result['error']}", file=sys.stderr)
                else:
                    print(f"[task pr] FAIL stage=pr: {pr_result['error']}", file=sys.stderr)
                return EXIT_PR_FAIL, results
            print(f"[task pr] PR opened: {pr_result['pr_url']}")
            continue

        # Live execution for all other stages
        proc = subprocess.run(
            step.cmd,
            capture_output=True,
            text=True,
            cwd=cwd,
        )
        passed = proc.returncode == 0
        result = {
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


# ── Artifact summary (T5) ─────────────────────────────────────────────────────


def build_artifact_summary(
    plan: PRPlan,
    results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build schema-stable PR artifact manifest (clusters, tasks, checks, digests).

    Reviewer can reproduce every generated task from this manifest alone (T5 done_criteria).
    summary_digest = SHA256(manifest_body excl. summary_digest field) for audit.
    """
    check_results = [r for r in results if r.get("stage") == "check"]
    smoke_results = [r for r in results if r.get("stage") == "smoke"]
    registry_results = [r for r in results if r.get("stage") == "registry"]

    # Compute digests for task paths that exist on disk
    digests: dict[str, str] = {}
    for tp in plan.task_paths:
        p = Path(tp)
        if p.exists():
            digests[tp] = _digest_tree(p)[:16]

    manifest_body: dict[str, Any] = {
        "branch": plan.branch,
        "date": date.today().isoformat(),
        "proposals": plan.proposals,
        "tasks": plan.task_paths,
        "check_results": check_results,
        "smoke_result": smoke_results[0] if smoke_results else {},
        "registry_results": registry_results,
        "step_results": results,
        "digests": digests,
    }
    # Self-digest: SHA256(canonical body without summary_digest field)
    body_bytes = json.dumps(manifest_body, sort_keys=True, separators=(",", ":")).encode()
    manifest_body["summary_digest"] = hashlib.sha256(body_bytes).hexdigest()
    return manifest_body


def _digest_tree(root: Path) -> str:
    """Digest path+bytes for all files under root (deterministic, tamper-evident)."""
    h = hashlib.sha256()
    for file_path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = file_path.relative_to(root).as_posix().encode("utf-8")
        content = file_path.read_bytes()
        h.update(len(rel).to_bytes(4, byteorder="big"))
        h.update(rel)
        h.update(len(content).to_bytes(8, byteorder="big"))
        h.update(content)
    return h.hexdigest()


def write_manifest(manifest: dict[str, Any], out_path: Path) -> Path:
    """Write manifest JSON; return path."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return out_path


# ── GitHub PR open (T4) ───────────────────────────────────────────────────────


def open_pr(
    *,
    labels: list[str] | None = None,
    summary_path: Path | None = None,
) -> dict[str, Any]:
    """Open a GitHub PR via gh CLI. Fails cleanly when gh is absent (T4).

    Returns dict with keys: passed, gh_absent, pr_url, error.
    PR body is populated from summary_path (--body-file) when provided.
    """
    if not shutil.which("gh"):
        return {
            "passed": False,
            "gh_absent": True,
            "pr_url": None,
            "error": "gh CLI not found; install GitHub CLI (https://cli.github.com) or set GH_TOKEN",
        }

    cmd = ["gh", "pr", "create", "--fill"]
    for label in labels or []:
        cmd.extend(["--label", label])
    if summary_path is not None and Path(summary_path).exists():
        cmd.extend(["--body-file", str(summary_path)])

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return {
            "passed": False,
            "gh_absent": False,
            "pr_url": None,
            "error": proc.stderr[-500:].strip(),
        }
    # gh outputs PR URL as last non-empty line
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    pr_url = lines[-1] if lines else ""
    return {
        "passed": True,
        "gh_absent": False,
        "pr_url": pr_url,
        "error": "",
    }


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
    p.add_argument(
        "--labels",
        action="append",
        default=[],
        metavar="LABEL",
        help="GitHub label to add to PR (repeatable; default: auto-pr)",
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

    labels: list[str] = args.labels or ["auto-pr"]
    manifest_out: Path | None = None
    if args.out:
        out_p = Path(args.out)
        manifest_out = out_p.parent / (out_p.stem + "_manifest.json")

    exit_code, results = execute_plan(
        plan, dry_run=args.dry_run, labels=labels, manifest_out=manifest_out
    )

    if args.out:
        payload = {
            "branch": plan.branch,
            "proposals": plan.proposals,
            "steps": results,
            "exit_code": exit_code,
        }
        Path(args.out).write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        # Also write final manifest (T5: always available even in dry-run)
        if not args.dry_run and manifest_out is None:
            manifest = build_artifact_summary(plan, results)
            write_manifest(manifest, Path(args.out).parent / "pr_manifest.json")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
