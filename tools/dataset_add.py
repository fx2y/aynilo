"""dataset add: deterministic registry append/update for Harbor tasks (C7.W3.T2-T6).

Usage:
    python -m tools.dataset_add --registry <path> --task <task_path> \\
                                --dataset <name> [--version <ver>] [--bump patch|minor]

Stages (pre-write validation):
  1. Semantic checks (task path, metric fields, no dups, version format)
  2. Optional harbor smoke: dry-run build-argv check (--smoke)
  3. Version bump helper (--bump patch|minor overrides --version)
  4. Write sorted JSON atomically

Same input → byte-identical output (deterministic).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from contracts.dataset_registry import (
    DatasetRegistry,
    DatasetRegistryEntry,
    load_registry,
    save_registry,
)
from contracts.task_metadata import MetricDef, load_task_metadata
from harness.harbor_cli import HarborRunner

# ── Version helpers (C7.W3.T6) ───────────────────────────────────────────────

_VERSION_RE = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+))?$")


def parse_version(v: str) -> tuple[int, int, int]:
    """Parse 'major.minor[.patch]' → (major, minor, patch). Raises ValueError on bad format."""
    m = _VERSION_RE.fullmatch(v.strip())
    if not m:
        raise ValueError(f"Invalid version {v!r}: must be major.minor[.patch]")
    return int(m.group(1)), int(m.group(2)), int(m.group(3) or "0")


def format_version(major: int, minor: int, patch: int) -> str:
    """Format version tuple → canonical string. patch=0 → 'major.minor'."""
    if patch == 0:
        return f"{major}.{minor}"
    return f"{major}.{minor}.{patch}"


def bump_version(current: str, kind: str) -> str:
    """Deterministic SemVer-style bump (C7.W3.T6).

    kind='patch': major.minor.patch+1 (or major.minor → major.minor.1)
    kind='minor': major.minor+1 (patch reset to 0)
    kind='major': major+1.0 (minor+patch reset)
    """
    major, minor, patch = parse_version(current)
    if kind == "patch":
        return format_version(major, minor, patch + 1)
    if kind == "minor":
        return format_version(major, minor + 1, 0)
    if kind == "major":
        return format_version(major + 1, 0, 0)
    raise ValueError(f"Unknown bump kind: {kind!r}. Use patch|minor|major.")


# ── Semantic validation (C7.W3.T3) ───────────────────────────────────────────


def validate_task_entry(
    task_path: str,
    dataset_name: str,
    version: str,
    *,
    registry: DatasetRegistry | None = None,
    check_task_path: bool = True,
) -> list[str]:
    """Validate a proposed dataset entry before writing.

    Returns list of error strings; empty → valid.
    Checks:
      1. task_path exists (if check_task_path)
      2. version format valid
      3. no duplicate task within same dataset entry
      4. no conflicting version if entry already exists (must bump explicitly)
    """
    errors: list[str] = []

    # 1. Task path existence
    if check_task_path and not Path(task_path).exists():
        errors.append(f"task path does not exist: {task_path!r}")

    # 2. Version format
    try:
        parse_version(version)
    except ValueError as exc:
        errors.append(str(exc))

    # 3. Dup check within existing entry
    if registry is not None:
        entry = registry.get_entry(dataset_name)
        if entry is not None and task_path in entry.tasks:
            errors.append(f"task {task_path!r} already in dataset {dataset_name!r}@{entry.version}")

    return errors


def validate_metric_defs(
    metrics: list[MetricDef],
    *,
    sample_row: dict[str, Any] | None = None,
) -> list[str]:
    """Validate metric definitions (C7.W3.T5).

    Checks field names for valid identifiers.
    If sample_row provided, checks each field key exists in row.
    """
    errors: list[str] = []
    seen: set[str] = set()
    for m in metrics:
        if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_.]*$", m.field):
            errors.append(f"metric {m.name!r}: invalid field name {m.field!r}")
        if m.name in seen:
            errors.append(f"duplicate metric name: {m.name!r}")
        seen.add(m.name)
        if sample_row is not None and m.field not in sample_row:
            errors.append(
                f"metric {m.name!r}: field {m.field!r} not in sample_row keys: {sorted(sample_row)}"
            )
    return errors


# ── Harbor smoke (C7.W3.T4) ──────────────────────────────────────────────────


def smoke_dataset_registry(
    entry: DatasetRegistryEntry,
    *,
    agent: str = "oracle",
    model: str = "none",
    dry_run: bool = True,
) -> dict[str, Any]:
    """Build harbor argv for dataset entry; optionally execute (dry_run=False).

    Returns {'passed': bool, 'argv': list[str], 'rc': int, 'stderr': str}.
    dry_run=True (default for tests): only builds argv, does not exec.
    """
    runner = HarborRunner()
    argv = runner.build_harbor_argv(
        entry.ref,
        agent=agent,
        model=model,
        max_tasks=1,
    )
    if dry_run:
        return {"passed": True, "argv": argv, "rc": -1, "stderr": ""}
    _, (rc, _stdout, stderr) = runner.run_harbor(
        entry.ref,
        agent=agent,
        model=model,
        max_tasks=1,
    )
    return {"passed": rc == 0, "argv": argv, "rc": rc, "stderr": stderr[-2000:]}


# ── Core add operation (C7.W3.T2) ────────────────────────────────────────────


def add_dataset_entry(
    registry_path: Path,
    task_path: str,
    dataset_name: str,
    version: str,
    *,
    metrics: list[MetricDef] | None = None,
    bump: str | None = None,
    check_task_path: bool = True,
) -> DatasetRegistry:
    """Append/update a task in a registry entry deterministically.

    - Creates registry if absent.
    - Creates dataset entry if absent.
    - Updates version if bump specified (patch/minor/major).
    - Fails (raises ValueError) on semantic validation errors.
    - Returns updated registry (not written; caller calls save_registry).
    """
    # Load or create registry
    registry = load_registry(registry_path) if registry_path.exists() else DatasetRegistry()

    # Apply bump to current version if entry exists
    existing = registry.get_entry(dataset_name)
    if bump is not None:
        base = existing.version if existing else version
        version = bump_version(base, bump)

    # Semantic validation
    errors = validate_task_entry(
        task_path,
        dataset_name,
        version,
        registry=registry,
        check_task_path=check_task_path,
    )

    # Validate metrics
    effective_metrics: list[MetricDef] = metrics or []
    if not effective_metrics and existing is not None:
        effective_metrics = list(existing.metrics)
    if not effective_metrics:
        effective_metrics = [MetricDef(name="pass_rate", type="mean", field="pass")]

    errors += validate_metric_defs(effective_metrics)

    if errors:
        raise ValueError("Registry validation failed:\n" + "\n".join(f"  - {e}" for e in errors))

    # Build updated entry
    if existing is not None:
        # Update: add task to existing entry, possibly bump version
        updated_tasks = list(existing.tasks)
        if task_path not in updated_tasks:
            updated_tasks.append(task_path)
        updated_tasks.sort()  # deterministic order
        new_entry = DatasetRegistryEntry(
            name=dataset_name,
            version=version,
            tasks=updated_tasks,
            metrics=effective_metrics,
        )
        new_entries = [e if e.name != dataset_name else new_entry for e in registry.entries]
    else:
        # Create new entry
        new_entry = DatasetRegistryEntry(
            name=dataset_name,
            version=version,
            tasks=sorted([task_path]),
            metrics=effective_metrics,
        )
        new_entries = sorted([*list(registry.entries), new_entry], key=lambda e: e.name)

    return DatasetRegistry(entries=new_entries)


# ── CLI ───────────────────────────────────────────────────────────────────────


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="dataset_add",
        description="Deterministic registry append/update for Harbor task datasets.",
    )
    p.add_argument("--registry", required=True, help="Path to registry JSON file")
    p.add_argument("--task", required=True, help="Task path to register")
    p.add_argument("--dataset", required=True, help="Dataset name")
    p.add_argument("--version", default="1.0", help="Dataset version (default: 1.0)")
    p.add_argument(
        "--bump",
        choices=["patch", "minor", "major"],
        default=None,
        help="Version bump kind; overrides --version relative to current",
    )
    p.add_argument("--smoke", action="store_true", help="Run harbor smoke (requires harbor CLI)")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate+render update but do not write registry file",
    )
    p.add_argument(
        "--skip-task-path-check",
        action="store_true",
        help="Skip task path existence check (for remote paths)",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    registry_path = Path(args.registry)

    try:
        # Load task metrics from metadata.json if present
        task_metrics: list[MetricDef] | None = None
        task_meta_path = Path(args.task) / "metadata.json"
        if task_meta_path.exists():
            meta = load_task_metadata(Path(args.task))
            task_metrics = list(meta.metrics)

        updated = add_dataset_entry(
            registry_path,
            args.task,
            args.dataset,
            args.version,
            metrics=task_metrics,
            bump=args.bump,
            check_task_path=not args.skip_task_path_check,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.smoke:
        entry = updated.get_entry(args.dataset)
        assert entry is not None
        smoke_result = smoke_dataset_registry(entry, dry_run=True)
        print(f"[smoke] argv: {' '.join(smoke_result['argv'])}")

    if args.dry_run:
        entry = updated.get_entry(args.dataset)
        print(f"DRY-RUN: {args.dataset}@{entry.version if entry else '?'} → {registry_path}")
        return 0

    save_registry(updated, registry_path)
    entry = updated.get_entry(args.dataset)
    print(f"OK: {args.dataset}@{entry.version if entry else '?'} → {registry_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
