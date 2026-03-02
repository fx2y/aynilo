"""task new: scaffold a Harbor task dir from the canonical template (C7.W1.T2).

Usage:
    python -m tools.task_new --name <task-name> [--out <parent-dir>]

Idempotence: refuses to overwrite an existing task dir (pass --force to replace).
Template rendering: replaces {{name}} placeholder in all text files.
"""

from __future__ import annotations

import argparse
import re
import shutil
import stat
import sys
from pathlib import Path

_TEMPLATE_DIR = Path(__file__).parent / "task_template"
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{0,62}[a-z0-9]$")

# Files that need {{name}} substitution
_TEXT_EXTENSIONS = {".md", ".yaml", ".yml", ".json", ".sh", ".txt", ""}


def _sanitize_name(name: str) -> str:
    """Lowercase, replace spaces/underscores with hyphens, strip unsafe chars."""
    name = name.lower().strip()
    name = re.sub(r"[\s_]+", "-", name)
    name = re.sub(r"[^a-z0-9\-]", "", name)
    name = re.sub(r"-+", "-", name).strip("-")
    return name


def _render_file(src: Path, dst: Path, name: str) -> None:
    """Copy src → dst, substituting {{name}} in text files."""
    if src.suffix in _TEXT_EXTENSIONS or src.suffix == "":
        try:
            text = src.read_text(encoding="utf-8")
            dst.write_text(text.replace("{{name}}", name), encoding="utf-8")
            # Shell scripts always executable; other files: preserve source bit
            if src.suffix == ".sh" or src.stat().st_mode & stat.S_IXUSR:
                dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP)
            return
        except UnicodeDecodeError:
            pass  # Fall through to binary copy
    shutil.copy2(src, dst)


def scaffold_task(name: str, out_parent: Path, *, force: bool = False) -> Path:
    """Render template into out_parent/<name>/.

    Returns the created task directory path.
    Raises FileExistsError if dir exists and force=False.
    Raises ValueError on invalid name.
    """
    clean = _sanitize_name(name)
    if not _NAME_RE.match(clean):
        raise ValueError(
            f"Task name {name!r} → {clean!r} is invalid. "
            "Use lowercase alphanumeric + hyphens, 2-64 chars."
        )

    dest = out_parent / clean
    if dest.exists():
        if not force:
            raise FileExistsError(f"Task dir already exists: {dest}. Use --force to overwrite.")
        shutil.rmtree(dest)

    # Walk template, recreating structure
    for src in sorted(_TEMPLATE_DIR.rglob("*")):
        rel = src.relative_to(_TEMPLATE_DIR)
        dst = dest / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            _render_file(src, dst, clean)

    return dest


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="task_new",
        description="Scaffold a Harbor task dir from the canonical template.",
    )
    p.add_argument("--name", required=True, help="Task name (will be sanitized)")
    p.add_argument(
        "--out",
        default="tasks",
        help="Parent directory for the new task dir (default: tasks/)",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing task dir",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    out_parent = Path(args.out)
    out_parent.mkdir(parents=True, exist_ok=True)
    try:
        dest = scaffold_task(args.name, out_parent, force=args.force)
        print(f"[task new] created: {dest}", file=sys.stdout)
    except (FileExistsError, ValueError) as exc:
        print(f"[task new] ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
