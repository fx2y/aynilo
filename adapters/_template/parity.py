"""Parity measurement: run tb on adapted tasks; record resolved rate ± std.

CLI: python -m adapters._template.parity --tasks ./tasks/mybench --out parity.json [--seeds 0 1 2]
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

from contracts.base import Model


class ParityReport(Model):
    """Machine-written parity result for an adapter run."""

    adapter: str
    dataset_path: str
    seeds: tuple[int, ...]
    resolved_mean: float
    resolved_std: float
    per_seed: tuple[float, ...]


class ParityParseError(ValueError):
    """Raised when tb output cannot be parsed into a resolved rate."""


def _tb_resolved_rate(tasks_path: Path, seed: int) -> float:
    """Run `tb run --agent oracle --seed <seed>`; return fraction resolved.

    Raises ParityParseError if tb is unavailable or output format is unexpected (C2.W5.T4).
    """
    proc = subprocess.run(
        ["tb", "run", "--dataset-path", str(tasks_path), "--agent", "oracle", f"--seed={seed}"],
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0 and not proc.stdout:
        raise ParityParseError(
            f"tb run failed (exit {proc.returncode}); stderr: {proc.stderr[:500]!r}"
        )
    # Parse stdout for "resolved: X/Y" pattern emitted by tb run
    for line in proc.stdout.splitlines():
        if "resolved:" in line.lower():
            parts = line.split(":")[-1].strip().split("/")
            if len(parts) == 2 and all(p.strip().isdigit() for p in parts):
                n, d = int(parts[0].strip()), int(parts[1].strip())
                if d == 0:
                    raise ParityParseError(f"tb reported 0 total tasks for seed {seed}")
                return n / d
    raise ParityParseError(
        f"tb output missing 'resolved: X/Y' for seed {seed}; got: {proc.stdout[:500]!r}"
    )


def run_parity_experiment(
    adapter: str,
    tasks_path: Path,
    seeds: tuple[int, ...] = (0, 1, 2, 3, 4),
) -> ParityReport:
    """Run tb oracle across seeds; compute mean ± std resolved rate."""
    rates = tuple(_tb_resolved_rate(tasks_path, seed) for seed in seeds)
    mean = sum(rates) / len(rates) if rates else 0.0
    variance = sum((r - mean) ** 2 for r in rates) / len(rates) if rates else 0.0
    return ParityReport(
        adapter=adapter,
        dataset_path=str(tasks_path),
        seeds=seeds,
        resolved_mean=mean,
        resolved_std=math.sqrt(variance),
        per_seed=rates,
    )


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Record adapter parity via tb oracle runs.")
    parser.add_argument("--tasks", required=True, type=Path, help="Adapted tasks dir")
    parser.add_argument("--out", required=True, type=Path, help="Output parity JSON path")
    parser.add_argument("--adapter", default="_template", help="Adapter name label")
    parser.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2, 3, 4])
    args = parser.parse_args(argv)

    report = run_parity_experiment(
        adapter=args.adapter,
        tasks_path=args.tasks,
        seeds=tuple(args.seeds),
    )
    args.out.write_text(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n")
    print(f"  wrote {args.out}")
    print(f"  resolved mean={report.resolved_mean:.3f} std={report.resolved_std:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
