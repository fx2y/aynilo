"""Sentinel drift gate: load JSONL sentinels, evaluate, check variance + correlation.

Enforces: pstdev(scores) <= max_stdev AND corr(scores, expected) >= min_corr.
CLI: python -m judge.drift --sentinels sentinels/v1.jsonl --max_stdev 0.05 --min_corr 0.98
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import statistics
from pathlib import Path
from typing import Any

from contracts.judge import LLMJudgeConfig
from judge.abi import JudgeAdapter, get_judge_adapter
from judge.llm import LLMJudge


def load_sentinels(path: Path) -> list[dict[str, Any]]:
    """Load JSONL sentinel rows; each must have id, prompt, answer, expected_score."""
    rows: list[dict[str, Any]] = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        row: dict[str, Any] = json.loads(line)
        for field in ("id", "prompt", "expected_score"):
            if field not in row:
                raise ValueError(f"Sentinel row missing {field!r}: {row}")
        rows.append(row)
    return rows


async def run_sentinels(
    adapter: JudgeAdapter,
    sentinels: list[dict[str, Any]],
    cfg: LLMJudgeConfig,
) -> list[float]:
    """Evaluate each sentinel; return list of obtained scores (same order)."""
    judge = LLMJudge()
    scores: list[float] = []
    for row in sentinels:
        prompt = str(row.get("prompt", "")) + "\nAnswer: " + str(row.get("answer", ""))
        verdict = await judge.run(prompt, cfg=cfg, adapter=adapter)
        scores.append(verdict.score)
    return scores


def _pearson_corr(xs: list[float], ys: list[float]) -> float:
    """Pearson correlation; returns NaN if std=0."""
    n = len(xs)
    if n < 2:
        return float("nan")
    mx, my = statistics.mean(xs), statistics.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=False))
    den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    return num / den if den else float("nan")


def assert_drift(
    scores: list[float],
    expected: list[float],
    *,
    max_stdev: float = 0.05,
    min_corr: float = 0.98,
) -> dict[str, float]:
    """Assert drift thresholds; raises AssertionError with diff report if violated.

    Returns metrics dict on success.
    """
    stdev = statistics.pstdev(scores) if len(scores) > 1 else 0.0
    corr = _pearson_corr(scores, expected)

    report: dict[str, float] = {
        "stdev": stdev,
        "corr": corr,
        "max_stdev": max_stdev,
        "min_corr": min_corr,
    }

    errors: list[str] = []
    if stdev > max_stdev:
        errors.append(f"stdev={stdev:.4f} > max_stdev={max_stdev}")
    if not math.isnan(corr) and corr < min_corr:
        errors.append(f"corr={corr:.4f} < min_corr={min_corr}")

    if errors:
        raise AssertionError("Sentinel drift detected: " + "; ".join(errors) + f" | {report}")

    return report


async def _async_main(args: argparse.Namespace) -> None:
    sentinels_path = Path(args.sentinels)
    sentinels = load_sentinels(sentinels_path)
    expected = [float(s["expected_score"]) for s in sentinels]

    cfg = LLMJudgeConfig(model=args.model, rubric_id=args.rubric, n=args.n)
    adapter = get_judge_adapter(args.adapter)

    scores = await run_sentinels(adapter, sentinels, cfg)
    report = assert_drift(scores, expected, max_stdev=args.max_stdev, min_corr=args.min_corr)
    print(f"Drift OK: {report}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sentinel drift gate")
    parser.add_argument("--sentinels", required=True, help="Path to JSONL sentinel file")
    parser.add_argument("--rubric", default="rubric/v1", help="Rubric ID")
    parser.add_argument("--model", default="stub", help="Model name")
    parser.add_argument("--adapter", default="stub", help="Judge adapter name")
    parser.add_argument("--max_stdev", type=float, default=0.05)
    parser.add_argument("--min_corr", type=float, default=0.98)
    parser.add_argument("--n", type=int, default=3, help="Self-consistency samples")
    args = parser.parse_args()
    asyncio.run(_async_main(args))


if __name__ == "__main__":
    main()
