#!/usr/bin/env python3
"""metric_gate: compare eval report vs baseline; exit 1 on regression.

Usage:
    uv run tools/metric_gate.py <new_report.json> <baseline.json> \\
        [--epsilon 0.02] [--cost-multiplier 1.1] [--latency-multiplier 1.1] \\
        [--out diff.json]

Score gate: new_score >= baseline_score - epsilon (lower is regression).
Cost gate:  new_cost  <= baseline_cost  * cost_multiplier  (higher is regression).
Latency gate: new_latency <= baseline_latency * latency_multiplier.
Missing cost/latency in either report: gate skipped for that metric.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Mapping
from pathlib import Path


def compute_economics(
    score: float,
    cost_usd: float,
    latency_s: float,
) -> tuple[float, float]:
    """Compute (score_per_dollar, score_per_sec); safe denominators (never div-by-zero).

    Centralized formula: C5.W2.T3. Callers must not duplicate this logic.
    0.0 cost_usd or latency_s → 0.0 returned (sentinel: "not measured").
    score_per_dollar = score / cost_usd  if cost_usd  > 0 else 0.0
    score_per_sec    = score / latency_s if latency_s > 0 else 0.0
    """
    spd = score / cost_usd if cost_usd > 0 else 0.0
    sps = score / latency_s if latency_s > 0 else 0.0
    return round(spd, 6), round(sps, 6)


def validate_report(report: Mapping[str, object]) -> list[str]:
    """Validate report fields; return list of violation strings (empty = valid).

    C5.W2.T4: fail closed on malformed fields; no silent coercion except declared defaults.
    Required: score (float, finite, in [0,1]).
    Optional numeric fields (cost_usd, latency_s, score_per_dollar, score_per_sec,
      advantage_ratio): must be finite float if present; negative only for advantage_ratio.
    """
    errors: list[str] = []
    if "score" not in report:
        errors.append("missing required field: score")
    else:
        score = report["score"]
        if not isinstance(score, int | float):
            errors.append(f"score: expected numeric, got {type(score).__name__}")
        else:
            score = float(score)
            if not math.isfinite(score):
                errors.append(f"score: must be finite, got {score}")
            elif not (0.0 <= score <= 1.0):
                errors.append(f"score: must be in [0,1], got {score}")
    for field in ("cost_usd", "latency_s", "score_per_dollar", "score_per_sec"):
        if field in report:
            val = report[field]
            if not isinstance(val, int | float):
                errors.append(f"{field}: expected numeric, got {type(val).__name__}")
            elif not math.isfinite(float(val)):
                errors.append(f"{field}: must be finite, got {val}")
            elif float(val) < 0.0:
                errors.append(f"{field}: must be >= 0, got {val}")
    if "advantage_ratio" in report:
        val = report["advantage_ratio"]
        if not isinstance(val, int | float):
            errors.append(f"advantage_ratio: expected numeric, got {type(val).__name__}")
        elif not math.isfinite(float(val)):
            errors.append(f"advantage_ratio: must be finite, got {val}")
    return errors


def _load(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"ERROR reading {path}: {exc}", file=sys.stderr)
        sys.exit(2)
    if not isinstance(data, dict):
        print(f"ERROR: {path} must be a JSON object", file=sys.stderr)
        sys.exit(2)
    return dict(data)


def run_gate(
    new: Mapping[str, object],
    baseline: Mapping[str, object],
    *,
    epsilon: float = 0.02,
    cost_multiplier: float = 1.1,
    latency_multiplier: float = 1.1,
) -> tuple[bool, list[str], dict[str, object]]:
    """Compare metrics; return (passed, failures, diffs). Pure: no I/O.

    Fails closed (C5.W2.T4): validates both reports before comparing.
    Offending path printed in failure message.
    """
    failures: list[str] = []
    diffs: dict[str, object] = {}

    # Validation gate (C5.W2.T4): malformed reports fail closed immediately.
    for label, report in (("new", new), ("baseline", baseline)):
        errs = validate_report(report)
        for e in errs:
            failures.append(f"[{label}] {e}")
    if failures:
        return False, failures, diffs

    # Score gate
    new_score = _as_float(new.get("score"), fallback=0.0)
    base_score = _as_float(baseline.get("score"), fallback=0.0)
    delta = new_score - base_score
    diffs["score"] = {"new": new_score, "base": base_score, "delta": round(delta, 6)}
    if delta < -epsilon:
        failures.append(
            f"score regression: {new_score:.4f} vs baseline {base_score:.4f}"
            f" (delta={delta:.4f}, epsilon={epsilon})"
        )

    # Cost gate (optional)
    new_cost = new.get("cost_usd")
    base_cost = baseline.get("cost_usd")
    if isinstance(new_cost, int | float) and isinstance(base_cost, int | float):
        new_cost = float(new_cost)
        base_cost = float(base_cost)
        if base_cost > 0:
            ratio = new_cost / base_cost
            diffs["cost_usd"] = {"new": new_cost, "base": base_cost, "ratio": round(ratio, 4)}
            if ratio > cost_multiplier:
                failures.append(
                    f"cost regression: {new_cost:.4f} vs baseline {base_cost:.4f}"
                    f" (ratio={ratio:.2f}, limit={cost_multiplier})"
                )

    # Latency gate (optional)
    new_lat = new.get("latency_s")
    base_lat = baseline.get("latency_s")
    if isinstance(new_lat, int | float) and isinstance(base_lat, int | float):
        new_lat = float(new_lat)
        base_lat = float(base_lat)
        if base_lat > 0:
            ratio = new_lat / base_lat
            diffs["latency_s"] = {"new": new_lat, "base": base_lat, "ratio": round(ratio, 4)}
            if ratio > latency_multiplier:
                failures.append(
                    f"latency regression: {new_lat:.2f}s vs baseline {base_lat:.2f}s"
                    f" (ratio={ratio:.2f}, limit={latency_multiplier})"
                )

    return len(failures) == 0, failures, diffs


def _as_float(value: object, *, fallback: float) -> float:
    if isinstance(value, int | float):
        return float(value)
    return fallback


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gate eval report against baseline")
    parser.add_argument("new_report", type=Path, help="Path to new eval report JSON")
    parser.add_argument("baseline", type=Path, help="Path to baseline report JSON")
    parser.add_argument("--epsilon", type=float, default=0.02, help="Score regression tolerance")
    parser.add_argument(
        "--cost-multiplier",
        type=float,
        default=1.1,
        dest="cost_multiplier",
        help="Max allowed cost ratio vs baseline",
    )
    parser.add_argument(
        "--latency-multiplier",
        type=float,
        default=1.1,
        dest="latency_multiplier",
        help="Max allowed latency ratio vs baseline",
    )
    parser.add_argument("--out", type=Path, default=None, help="Write diff JSON to this path")
    args = parser.parse_args(argv)

    new = _load(args.new_report)
    baseline = _load(args.baseline)

    passed, failures, diffs = run_gate(
        new,
        baseline,
        epsilon=args.epsilon,
        cost_multiplier=args.cost_multiplier,
        latency_multiplier=args.latency_multiplier,
    )

    result = {"passed": passed, "diffs": diffs, "failures": failures}

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2) + "\n")

    if failures:
        for f in failures:
            print(f"GATE FAIL: {f}", file=sys.stderr)
        return 1

    print("GATE PASS", file=sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
