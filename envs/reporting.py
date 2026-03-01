"""EvalReport: eval report schema with score/cost/latency/economics (C5.W2.T2, C5.K3).

Stable field order via Model (frozen Pydantic); score_per_dollar+score_per_sec derived.
Economics formula centralized in tools.metric_gate.compute_economics (C5.W2.T3).
Writes to eval_reports/<run_id>/<step>.json convention.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from pydantic import model_validator

from contracts.base import Model

# Sentinel for "advantage_ratio not measured" (C5.W2.T5).
_UNKNOWN = -1.0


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
    # Advantage health (C5.W2.T5): non-zero advantage ratio; -1.0 = unknown/unavailable.
    advantage_ratio: float = _UNKNOWN

    @model_validator(mode="after")
    def _fill_derived(self) -> EvalReport:
        from tools.metric_gate import compute_economics  # avoid circular at import time

        ts = self.ts or datetime.datetime.now(datetime.UTC).isoformat()
        spd, sps = compute_economics(self.score, self.cost_usd, self.latency_s)
        object.__setattr__(self, "ts", ts)
        object.__setattr__(self, "score_per_dollar", spd)
        object.__setattr__(self, "score_per_sec", sps)
        return self


def write_report(report: EvalReport, path: Path) -> None:
    """Write report as stable JSON to path; creates parent dirs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.model_dump(), indent=2, sort_keys=True) + "\n")
