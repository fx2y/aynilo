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
    """Run `tb run --agent oracle`; return resolved rate from run_metadata.json.

    `seed` labels the experiment run (for ParityReport); tb 0.2.18 has no --seed flag.
    Raises ParityParseError if tb is unavailable or output cannot be parsed (C2.W5.T4).
    """
    import tempfile
    import uuid as _uuid

    run_id = f"parity-s{seed}-{_uuid.uuid4().hex[:8]}"
    with tempfile.TemporaryDirectory() as tmp_out:
        proc = subprocess.run(
            [
                "tb",
                "run",
                "--dataset-path",
                str(tasks_path),
                "--agent",
                "oracle",
                "--run-id",
                run_id,
                "--output-path",
                tmp_out,
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        # Primary: parse run_metadata.json accuracy (structured, stable)
        meta_path = Path(tmp_out) / run_id / "run_metadata.json"
        if meta_path.exists():
            try:
                data = json.loads(meta_path.read_text())
                acc = data.get("accuracy")
                if acc is not None:
                    return float(acc)
            except (json.JSONDecodeError, ValueError, TypeError):
                pass

    if proc.returncode != 0 and not proc.stdout:
        raise ParityParseError(
            f"tb run failed (exit {proc.returncode}); stderr: {proc.stderr[:500]!r}"
        )
    # Fallback: parse stdout for "Accuracy: X.XX%" pattern from tb console output
    for line in proc.stdout.splitlines():
        line_lower = line.lower()
        if "accuracy:" in line_lower:
            after = line.split(":", 1)[-1].strip().rstrip("%").replace(",", ".")
            try:
                val = float(after)
                return val / 100.0 if val > 1.0 else val
            except ValueError:
                pass
    raise ParityParseError(
        f"tb output missing resolved rate for seed {seed}; stdout: {proc.stdout[:500]!r}"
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
