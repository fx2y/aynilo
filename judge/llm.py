"""JSON-only LLM judge: median-of-3, pinned rubric+model, parse failures are hard failures.

No prose parse path; freeform output from LLM is LLM_JUDGE_PARSE immediately.
temperature=0 + n=3 + median aggregation kills variance.
"""

from __future__ import annotations

import json
import statistics

from contracts.judge import LLMJudgeConfig
from judge.abi import JudgeAdapter
from judge.types import JudgeReason, JudgeVerdict

# Required fields in LLM judge JSON response.
_REQUIRED_FIELDS = {"score", "rationale_short", "evidence", "tags"}


def parse_llm_verdict(raw: str) -> dict[str, object]:
    """Parse strict JSON from LLM; raises ValueError on any non-conformance.

    No fallback, no heuristic extraction. Freeform prose → ValueError.
    """
    try:
        data: dict[str, object] = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM output is not valid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"LLM output must be a JSON object; got {type(data).__name__}")

    missing = _REQUIRED_FIELDS - data.keys()
    if missing:
        raise ValueError(f"LLM output missing required fields: {sorted(missing)}")

    score = data.get("score")
    if not isinstance(score, int | float):
        raise ValueError(f"'score' must be a number; got {type(score).__name__}")
    if not (0.0 <= float(score) <= 1.0):
        raise ValueError(f"'score' must be in [0, 1]; got {score}")

    # C3.W3.T5: deep type + size validation on remaining required fields.
    rationale_short = data.get("rationale_short")
    if not isinstance(rationale_short, str):
        raise ValueError(f"'rationale_short' must be str; got {type(rationale_short).__name__}")
    if len(rationale_short) > 2000:
        raise ValueError(f"'rationale_short' exceeds 2000 chars (got {len(rationale_short)})")

    evidence = data.get("evidence")
    if not isinstance(evidence, list):
        raise ValueError(f"'evidence' must be a list; got {type(evidence).__name__}")
    if len(evidence) > 50:
        raise ValueError(f"'evidence' list exceeds 50 items (got {len(evidence)})")
    for i, item in enumerate(evidence):
        if not isinstance(item, dict):
            raise ValueError(f"'evidence[{i}]' must be a dict; got {type(item).__name__}")

    tags = data.get("tags")
    if not isinstance(tags, list):
        raise ValueError(f"'tags' must be a list; got {type(tags).__name__}")
    if len(tags) > 50:
        raise ValueError(f"'tags' list exceeds 50 items (got {len(tags)})")
    for i, tag in enumerate(tags):
        if not isinstance(tag, str):
            raise ValueError(f"'tags[{i}]' must be str; got {type(tag).__name__}")

    return data


def median_score(scores: list[float]) -> float:
    """Median of scores; kills variance. S24 from HTN spec."""
    if not scores:
        raise ValueError("Cannot compute median of empty list")
    return sorted(scores)[len(scores) // 2]


class LLMJudge:
    """Call adapter n times; aggregate by median; hard-fail on parse error."""

    async def run(
        self,
        prompt: str,
        *,
        cfg: LLMJudgeConfig,
        adapter: JudgeAdapter,
    ) -> JudgeVerdict:
        """Evaluate prompt with pinned config; return typed JudgeVerdict.

        Parse failure on any of the n calls → LLM_JUDGE_PARSE immediately.
        """
        scores: list[float] = []
        raw_responses: list[dict[str, object]] = []

        for _ in range(cfg.n):
            raw = await adapter.evaluate(prompt, cfg=cfg)
            try:
                parsed = parse_llm_verdict(raw)
            except ValueError as exc:
                return JudgeVerdict(
                    passed=False,
                    score=0.0,
                    reason=JudgeReason.LLM_JUDGE_PARSE,
                    details={"parse_error": str(exc), "raw_response": raw},
                )
            scores.append(float(parsed["score"]))  # type: ignore[arg-type]
            raw_responses.append(parsed)

        score = median_score(scores)
        passed = score >= 1.0  # Deterministic threshold for binary tasks.

        # Aggregated evidence from median-selected response.
        median_idx = len(scores) // 2
        sorted_indices = sorted(range(len(scores)), key=lambda i: scores[i])
        representative = raw_responses[sorted_indices[median_idx]]

        return JudgeVerdict(
            passed=passed,
            score=score,
            reason=JudgeReason.PASS if passed else JudgeReason.TEST_FAIL,
            details={
                "judge_type": "llm",  # C4.K4: always tag for fallback visibility
                "model": cfg.model,
                "rubric_id": cfg.rubric_id,
                "n": cfg.n,
                "all_scores": scores,
                "score_stdev": statistics.pstdev(scores) if len(scores) > 1 else 0.0,
                "representative": representative,
            },
        )
