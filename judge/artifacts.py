"""Judge triage artifacts: log tails, repro script, junit collection.

All paths content-addressed via sha256; never inline bulk blobs into contracts.
"""

from __future__ import annotations

import hashlib
import shlex
from pathlib import Path
from typing import Any


def tail_log(path: Path, n: int = 200) -> str:
    """Return last n lines of a log file; empty string if missing."""
    if not path.exists():
        return ""
    lines = path.read_text(errors="replace").splitlines()
    return "\n".join(lines[-n:])


def write_repro(
    out_dir: Path,
    cmd: list[str],
    env: dict[str, str],
) -> Path:
    """Write a minimal repro shell script to out_dir/repro.sh; return path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = ["#!/usr/bin/env bash", "set -euo pipefail", ""]
    for k, v in sorted(env.items()):
        lines.append(f"export {k}={shlex.quote(v)}")
    if env:
        lines.append("")
    lines.append(" ".join(shlex.quote(a) for a in cmd))
    script = "\n".join(lines) + "\n"
    path = out_dir / "repro.sh"
    path.write_text(script)
    return path


def _sha256_hex(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def collect_judge_artifacts(
    task_dir: Path,
    artifacts_dir: Path,
    *,
    stdout: str = "",
    stderr: str = "",
    cmd: list[str] | None = None,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Collect triage artifacts for a non-pass verdict.

    Returns a dict of artifact refs (name -> sha256 digest or local path).
    Always produces stdout_tail/stderr_tail; adds junit_ref if junit.xml present.
    """
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    refs: dict[str, Any] = {}

    # Tail logs from in-memory strings (primary path for subprocess output).
    for name, content in (("stdout_tail", stdout), ("stderr_tail", stderr)):
        if content:
            lines = content.splitlines()
            tail = "\n".join(lines[-200:])
            tail_bytes = tail.encode()
            digest = _sha256_hex(tail_bytes)
            (artifacts_dir / f"{name}.txt").write_bytes(tail_bytes)
            refs[name] = digest

    # JUnit XML if pytest produced it.
    junit = artifacts_dir / "junit.xml"
    if junit.exists():
        digest = _sha256_hex(junit.read_bytes())
        refs["junit_ref"] = digest

    # Repro script (optional; skip if no cmd).
    if cmd:
        repro_path = write_repro(artifacts_dir, cmd, env or {})
        refs["repro_ref"] = _sha256_hex(repro_path.read_bytes())

    return refs
