"""failure_mine: ingest + cluster + rank + propose tasks from Harbor trace failures (C7.W4.T1-T4).

Usage:
    python -m tools.failure_mine --store <runs_root> [--out <report.json>] [--dry-run]
    python -m tools.failure_mine --store <runs_root> --proposals --task-out <dir>

Stages:
  T1: ingest_failures  - scan runs/ trace.jsonl for fail rows; zero-drop raw
  T2: extract_signature - (task,err[:500],tools[:8]) -> sha256[:16]
  T3: rank_clusters    - group by sig; rank by freq/impact/recency; deterministic
  T4: generate_proposals - emit candidate task proposals (min repro + anti-cheat hints)

Reuse: harness.store.RunStore paths; harness.normalize.trace_row_from_event raw field.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_DEFAULT_STORE_ROOT = Path("runs")
_SENTINEL_SCORE = -1.0  # unknown impact sentinel


# ── T1: Failure ingest ───────────────────────────────────────────────────────


def ingest_failures(store_root: Path) -> list[dict[str, Any]]:
    """Scan runs/<run_id>/trace.jsonl; collect rows with status='fail' or non-zero exit.

    Deterministic: runs sorted by name; rows in file order.
    Zero-drop: full row preserved under 'raw' key (reuses C2 zero-drop convention).
    """
    failures: list[dict[str, Any]] = []
    store = Path(store_root)
    if not store.exists():
        return failures

    for run_dir in sorted(store.iterdir()):
        if not run_dir.is_dir():
            continue
        trace = run_dir / "trace.jsonl"
        if not trace.exists():
            continue
        for line in trace.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row: dict[str, Any] = json.loads(line)
            except json.JSONDecodeError:
                continue
            if _is_failure(row):
                failures.append(
                    {
                        "run_id": run_dir.name,
                        "task_id": row.get("task_id", ""),
                        "task_version": row.get("task_version", ""),
                        "step": row.get("step", -1),
                        "tool": row.get("tool", ""),
                        "error": _extract_error(row),
                        "reward": row.get("reward"),
                        "raw": row,  # zero-drop (C2 convention)
                    }
                )
    return failures


def _is_failure(row: dict[str, Any]) -> bool:
    """Detect failure: explicit status field, reward sentinel, or done_reason."""
    status = row.get("status", "")
    if status in ("fail", "error", "failed"):
        return True
    reward = row.get("reward")
    if isinstance(reward, int | float) and reward < 0:
        return True
    done_reason = str(row.get("done_reason", ""))
    if done_reason in ("error", "timeout", "crash"):
        return True
    # Harbor event raw field: check nested status
    raw = row.get("raw", {})
    return isinstance(raw, dict) and raw.get("status") in ("fail", "error", "failed")


def _extract_error(row: dict[str, Any]) -> str:
    """Extract best error string from row; fallback chain."""
    for key in ("error", "stderr", "message"):
        v = row.get(key) or (row.get("raw", {}) or {}).get(key, "")
        if v:
            return str(v)[:2000]
    return ""


# ── T2: Signature extraction ─────────────────────────────────────────────────


def extract_signature(
    task_id: str,
    error: str,
    tools: list[str],
) -> str:
    """Derive stable signature ID: sha256[:16] of canonical (task,err[:500],tools[:8]) tuple.

    Equivalent failures → identical signature.
    Deterministic: same inputs always → same output.
    """
    canonical = repr((task_id, error[:500], tuple(tools[:8])))
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]


def _extract_tools(records: list[dict[str, Any]], run_id: str, task_id: str) -> list[str]:
    """Collect ordered tool sequence for a (run_id, task_id) pair from records."""
    return [
        str(r.get("tool", ""))
        for r in records
        if r["run_id"] == run_id and r["task_id"] == task_id and r.get("tool")
    ]


def annotate_signatures(failures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add 'sig' field to each failure record in-place (returns same list).

    Tools extracted from all records sharing same (run_id, task_id).
    """
    # Build tool sequences per (run_id, task_id)
    tool_map: dict[tuple[str, str], list[str]] = defaultdict(list)
    for rec in failures:
        key = (rec["run_id"], rec["task_id"])
        if rec.get("tool"):
            tool_map[key].append(rec["tool"])

    annotated = []
    for rec in failures:
        key = (rec["run_id"], rec["task_id"])
        tools = tool_map.get(key, [])
        sig = extract_signature(rec["task_id"], rec["error"], tools)
        annotated.append({**rec, "sig": sig, "tools": tools})
    return annotated


# ── T3: Cluster ranking ───────────────────────────────────────────────────────


@dataclass
class Cluster:
    sig: str
    task_id: str
    error_sample: str
    tools_sample: list[str]
    run_ids: list[str] = field(default_factory=list)
    freq: int = 0
    # impact = negative sum of rewards (higher = worse)
    impact: float = 0.0
    # recency = max run_id alphabetically (deterministic proxy for latest)
    recency: str = ""


def rank_clusters(annotated: list[dict[str, Any]]) -> list[Cluster]:
    """Group annotated failure records by signature; rank deterministically.

    Sort key: (-freq, -impact, -recency) → highest frequency first.
    Stable: same input → same order.
    """
    by_sig: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in annotated:
        by_sig[rec["sig"]].append(rec)

    clusters: list[Cluster] = []
    for sig, recs in sorted(by_sig.items()):  # sort by sig for reproducibility
        run_ids = sorted({r["run_id"] for r in recs})
        total_reward = sum(
            float(r["reward"]) for r in recs if isinstance(r.get("reward"), int | float)
        )
        impact = -total_reward  # negative reward = positive impact score
        recency = max(run_ids) if run_ids else ""
        sample = recs[0]
        clusters.append(
            Cluster(
                sig=sig,
                task_id=sample["task_id"],
                error_sample=sample["error"],
                tools_sample=sample.get("tools", [])[:8],
                run_ids=run_ids,
                freq=len(recs),
                impact=impact,
                recency=recency,
            )
        )

    # Deterministic rank: freq desc, impact desc, recency desc
    clusters.sort(key=lambda c: (-c.freq, -c.impact, c.recency), reverse=False)
    # secondary: by sig for tie-breaking stability
    clusters.sort(key=lambda c: (-c.freq, -c.impact, [-ord(x) for x in c.recency], c.sig))
    return clusters


# ── T4: Proposal generation ───────────────────────────────────────────────────

_PROPOSAL_SCHEMA_REQUIRED = frozenset(
    {"sig", "task_id", "error_sample", "run_ids", "freq", "repro_steps", "anti_cheat_hints"}
)


def generate_proposals(clusters: list[Cluster]) -> list[dict[str, Any]]:
    """Emit candidate task proposals with min repro steps + anti-cheat hints.

    Template: mirrors task scaffold (S7-01) + anti-cheat probe list (C7.K5).
    Each proposal passes _validate_proposal().
    """
    proposals: list[dict[str, Any]] = []
    for c in clusters:
        proposal = _build_proposal(c)
        _validate_proposal(proposal)
        proposals.append(proposal)
    return proposals


def _build_proposal(c: Cluster) -> dict[str, Any]:
    """Build proposal dict from cluster; template-driven, not ad-hoc."""
    task_name = _proposal_task_name(c)
    repro_steps = _build_repro_steps(c)
    anti_cheat = _build_anti_cheat_hints(c)
    return {
        "sig": c.sig,
        "task_id": c.task_id,
        "proposed_task_name": task_name,
        "error_sample": c.error_sample[:500],
        "tools_sample": c.tools_sample,
        "run_ids": c.run_ids,
        "freq": c.freq,
        "impact": c.impact,
        "recency": c.recency,
        "repro_steps": repro_steps,
        "anti_cheat_hints": anti_cheat,
        # Scaffold template pointer (S7-01 layout)
        "scaffold": {
            "instruction": f"Fix: {c.error_sample[:120]}",
            "tests": "pytest -q  # must pass deterministically",
            "oracle": "bash oracle/run.sh  # proves solvable",
            "metadata": {
                "name": task_name,
                "version": "0.1",
                "metrics": [{"name": "pass_rate", "type": "mean", "field": "pass"}],
            },
        },
    }


def _proposal_task_name(c: Cluster) -> str:
    """Derive stable task name from cluster sig + task_id prefix."""
    prefix = (c.task_id or "unknown")[:20].lower().replace(" ", "-").replace("_", "-")
    return f"fix-{prefix}-{c.sig[:8]}"


def _build_repro_steps(c: Cluster) -> list[str]:
    """Minimal repro recipe with runnable artifact identity."""
    steps = []
    if c.run_ids:
        first_ref = c.run_ids[0]
        if _is_sha256_hex(first_ref):
            steps.append(f"python -m tools.repro --trace {first_ref} --ex <ex_id> --run-tests")
        else:
            steps.append(f'rg -n "status|error|done_reason|reward" runs/{first_ref}/trace.jsonl')
            steps.append(
                "# If trace row has shard_digest, run: python -m tools.repro --trace <digest> --ex <ex_id> --run-tests"
            )
    steps.append(f"# Error: {c.error_sample[:200]}")
    if c.tools_sample:
        steps.append(f"# Tool sequence: {' -> '.join(c.tools_sample)}")
    return steps


def _is_sha256_hex(value: str) -> bool:
    if len(value) != 64:
        return False
    return all(ch in "0123456789abcdef" for ch in value)


def _build_anti_cheat_hints(c: Cluster) -> list[str]:
    """Anti-cheat probes per C7.K5 (exploit probes are cheap)."""
    hints = [
        "Forbid editing tests/ or oracle/ directly",
        "Forbid writing to solution path via symlink",
        "Assert test.sh is immutable (hash check before+after)",
    ]
    if c.tools_sample:
        hints.append(f"Assert tool sequence is non-trivial (saw: {c.tools_sample[:3]})")
    return hints


def _validate_proposal(p: dict[str, Any]) -> None:
    """Fail closed: raise ValueError if required proposal fields missing."""
    missing = _PROPOSAL_SCHEMA_REQUIRED - p.keys()
    if missing:
        raise ValueError(f"Proposal missing required fields: {sorted(missing)}")


# ── CLI ───────────────────────────────────────────────────────────────────────


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="failure_mine",
        description="Mine Harbor trace failures: ingest → cluster → rank → propose.",
    )
    p.add_argument("--store", default=str(_DEFAULT_STORE_ROOT), help="Runs store root (runs/)")
    p.add_argument("--out", default="-", help="Output JSON report path (- for stdout)")
    p.add_argument(
        "--dry-run", action="store_true", help="Print cluster summary only; no file writes"
    )
    p.add_argument("--proposals", action="store_true", help="Include full proposals in output")
    p.add_argument("--top", type=int, default=20, help="Top N clusters to emit (default: 20)")
    return p.parse_args(argv)


def run(argv: list[str] | None = None) -> int:
    """Main entry point; returns exit code."""
    args = _parse_args(argv)
    store_root = Path(args.store)

    failures = ingest_failures(store_root)
    if not failures:
        print("No failures found.", file=sys.stderr)
        report = {"clusters": [], "proposals": [], "total_failures": 0}
    else:
        annotated = annotate_signatures(failures)
        clusters = rank_clusters(annotated)[: args.top]
        proposals = generate_proposals(clusters) if args.proposals else []
        report = {
            "total_failures": len(failures),
            "total_clusters": len(clusters),
            "clusters": [
                {
                    "sig": c.sig,
                    "task_id": c.task_id,
                    "freq": c.freq,
                    "impact": c.impact,
                    "recency": c.recency,
                    "run_ids": c.run_ids,
                    "error_sample": c.error_sample[:200],
                }
                for c in clusters
            ],
            "proposals": proposals,
        }

    if args.dry_run:
        print(f"total_failures={report['total_failures']}")
        print(f"total_clusters={report.get('total_clusters', 0)}")
        return 0

    payload = json.dumps(report, indent=2, sort_keys=True)
    if args.out == "-":
        print(payload)
    else:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload + "\n", encoding="utf-8")
        print(f"Report written: {out}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(run())
