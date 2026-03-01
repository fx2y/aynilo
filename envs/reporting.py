"""EvalReport: eval report schema with score/cost/latency/economics (C5.W2.T2, C5.K3).

Stable field order via Model (frozen Pydantic); score_per_dollar+score_per_sec derived.
Writes to eval_reports/<run_id>/<step>.json convention.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from pydantic import model_validator

from contracts.base import Model


class EvalReport(Model):
    """Eval report: score + economics + provenance hashes."""

    model: str
    score: float
    cost_usd: float = 0.0
    latency_s: float = 0.0
    rollout_count: int = 0
    config_hash: str = ""
    env_hash: str = ""
    ts: str = ""  # ISO-8601; auto-filled if empty
    # Pareto economics (C5.K3): derived; 0.0 when cost/latency=0
    score_per_dollar: float = 0.0
    score_per_sec: float = 0.0

    @model_validator(mode="after")
    def _fill_derived(self) -> EvalReport:
        ts = self.ts or datetime.datetime.now(datetime.UTC).isoformat()
        spd = self.score / self.cost_usd if self.cost_usd > 0 else 0.0
        sps = self.score / self.latency_s if self.latency_s > 0 else 0.0
        object.__setattr__(self, "ts", ts)
        object.__setattr__(self, "score_per_dollar", round(spd, 6))
        object.__setattr__(self, "score_per_sec", round(sps, 6))
        return self


def write_report(report: EvalReport, path: Path) -> None:
    """Write report as stable JSON to path; creates parent dirs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.model_dump(), indent=2, sort_keys=True) + "\n")
