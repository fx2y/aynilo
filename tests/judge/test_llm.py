"""Tests: judge/llm.py - parse_llm_verdict, median_score, LLMJudge (stub adapter)."""

from __future__ import annotations

import pytest

from contracts.judge import LLMJudgeConfig
from judge.abi import StubJudgeAdapter
from judge.llm import LLMJudge, median_score, parse_llm_verdict
from judge.types import JudgeReason

_CFG = LLMJudgeConfig(model="gpt-4.1-mini", rubric_id="rubric/v1", n=3)
_GOOD_JSON = '{"score":1.0,"rationale_short":"correct","evidence":[],"tags":[]}'
_BAD_PROSE = "The answer looks correct to me."


class TestParseLlmVerdict:
    def test_valid_json_parses(self) -> None:
        d = parse_llm_verdict(_GOOD_JSON)
        assert d["score"] == 1.0
        assert "evidence" in d

    def test_prose_raises(self) -> None:
        with pytest.raises(ValueError, match="not valid JSON"):
            parse_llm_verdict(_BAD_PROSE)

    def test_missing_score_raises(self) -> None:
        with pytest.raises(ValueError, match="missing"):
            parse_llm_verdict('{"rationale_short":"x","evidence":[],"tags":[]}')

    def test_score_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="score"):
            parse_llm_verdict('{"score":2.5,"rationale_short":"x","evidence":[],"tags":[]}')

    def test_non_object_raises(self) -> None:
        with pytest.raises(ValueError, match="object"):
            parse_llm_verdict("[1,2,3]")

    def test_invalid_json_raises(self) -> None:
        with pytest.raises(ValueError, match="not valid JSON"):
            parse_llm_verdict("{broken}")


class TestMedianScore:
    def test_single(self) -> None:
        assert median_score([0.8]) == 0.8

    def test_three_sorted(self) -> None:
        assert median_score([0.0, 0.5, 1.0]) == 0.5

    def test_three_unsorted(self) -> None:
        assert median_score([1.0, 0.0, 0.5]) == 0.5

    def test_empty_raises(self) -> None:
        with pytest.raises(ValueError):
            median_score([])

    def test_even_n_picks_lower_median(self) -> None:
        # len=4 → index 2 of sorted
        assert median_score([0.2, 0.4, 0.6, 0.8]) == 0.6


class TestLLMJudge:
    def _run(self, adapter: StubJudgeAdapter, cfg: LLMJudgeConfig) -> object:
        import asyncio

        return asyncio.run(LLMJudge().run("test prompt", cfg=cfg, adapter=adapter))

    def test_pass_on_score_1(self) -> None:
        verdict = self._run(StubJudgeAdapter(_GOOD_JSON), _CFG)
        from judge.types import JudgeVerdict

        assert isinstance(verdict, JudgeVerdict)
        assert verdict.passed is True  # type: ignore[union-attr]
        assert verdict.score == 1.0  # type: ignore[union-attr]

    def test_fail_on_score_0(self) -> None:
        low = '{"score":0.0,"rationale_short":"wrong","evidence":[],"tags":[]}'
        verdict = self._run(StubJudgeAdapter(low), _CFG)
        assert verdict.passed is False  # type: ignore[union-attr]

    def test_parse_fail_returns_llm_judge_parse(self) -> None:
        verdict = self._run(StubJudgeAdapter(_BAD_PROSE), _CFG)
        assert verdict.reason == JudgeReason.LLM_JUDGE_PARSE  # type: ignore[union-attr]
        assert verdict.passed is False  # type: ignore[union-attr]
        assert verdict.score == 0.0  # type: ignore[union-attr]

    def test_details_contain_model_info(self) -> None:
        verdict = self._run(StubJudgeAdapter(_GOOD_JSON), _CFG)
        d = verdict.details  # type: ignore[union-attr]
        assert d["model"] == "gpt-4.1-mini"
        assert d["rubric_id"] == "rubric/v1"
        assert d["n"] == 3

    def test_stdev_in_details(self) -> None:
        verdict = self._run(StubJudgeAdapter(_GOOD_JSON), _CFG)
        assert "score_stdev" in verdict.details  # type: ignore[union-attr]


class TestParseLlmVerdictStrictSchema:
    """C3.W3.T5: deep type/size validation on evidence/tags/rationale."""

    def test_rationale_must_be_string(self) -> None:
        j = '{"score":1.0,"rationale_short":123,"evidence":[],"tags":[]}'
        with pytest.raises(ValueError, match="rationale_short"):
            parse_llm_verdict(j)

    def test_rationale_too_long_raises(self) -> None:
        long_rationale = "x" * 2001
        j = f'{{"score":1.0,"rationale_short":"{long_rationale}","evidence":[],"tags":[]}}'
        with pytest.raises(ValueError, match="2000"):
            parse_llm_verdict(j)

    def test_evidence_must_be_list(self) -> None:
        j = '{"score":1.0,"rationale_short":"ok","evidence":"bad","tags":[]}'
        with pytest.raises(ValueError, match="evidence"):
            parse_llm_verdict(j)

    def test_evidence_items_must_be_dicts(self) -> None:
        j = '{"score":1.0,"rationale_short":"ok","evidence":["not_a_dict"],"tags":[]}'
        with pytest.raises(ValueError, match="evidence"):
            parse_llm_verdict(j)

    def test_tags_must_be_list(self) -> None:
        j = '{"score":1.0,"rationale_short":"ok","evidence":[],"tags":{"x":1}}'
        with pytest.raises(ValueError, match="tags"):
            parse_llm_verdict(j)

    def test_tags_items_must_be_strings(self) -> None:
        j = '{"score":1.0,"rationale_short":"ok","evidence":[],"tags":[1,2,3]}'
        with pytest.raises(ValueError, match="tags"):
            parse_llm_verdict(j)

    def test_valid_with_evidence_and_tags(self) -> None:
        j = '{"score":0.5,"rationale_short":"partial","evidence":[{"key":"val"}],"tags":["tag1"]}'
        data = parse_llm_verdict(j)
        assert data["score"] == 0.5
        assert data["tags"] == ["tag1"]
