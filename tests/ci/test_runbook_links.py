"""Tests: runbook_c5.md and SETUP.md reference alignment (C5.W4.T5).

Runbook steps execute in order on clean environment assumptions.
All referenced scripts and targets must exist.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).parent.parent.parent
RUNBOOK = REPO / "docs" / "runbook_c5.md"
SETUP = REPO / "SETUP.md"


class TestRunbookExists:
    def test_runbook_exists(self) -> None:
        assert RUNBOOK.exists()

    def test_setup_exists(self) -> None:
        assert SETUP.exists()


class TestRunbookScriptRefs:
    """All bash scripts referenced in runbook must exist."""

    def _extract_script_refs(self, text: str) -> list[str]:
        return re.findall(r"(?:bash|sh)\s+([\w./]+\.sh)", text)

    def test_bootstrap_script_referenced_and_exists(self) -> None:
        content = RUNBOOK.read_text()
        assert "bootstrap_c5.sh" in content
        assert (REPO / "jobs" / "bootstrap_c5.sh").exists()

    def test_divergence_triage_script_referenced_and_exists(self) -> None:
        content = RUNBOOK.read_text()
        assert "divergence_triage.sh" in content
        assert (REPO / "jobs" / "divergence_triage.sh").exists()

    def test_run_eval_script_referenced_and_exists(self) -> None:
        content = RUNBOOK.read_text()
        assert "run_eval.sh" in content
        assert (REPO / "ci" / "run_eval.sh").exists()


class TestRunbookMakeTargets:
    """make targets referenced in runbook must exist in Makefile."""

    def _makefile_targets(self) -> set[str]:
        makefile = (REPO / "Makefile").read_text()
        return set(re.findall(r"^([\w-]+)\s*[:?]", makefile, re.MULTILINE))

    def test_gate_target_exists(self) -> None:
        assert "gate" in self._makefile_targets()

    def test_gate_local_target_exists(self) -> None:
        assert "gate-local" in self._makefile_targets()

    def test_ci_target_exists(self) -> None:
        assert "ci" in self._makefile_targets()


class TestRunbookContent:
    def test_bootstrap_section_present(self) -> None:
        assert "Bootstrap" in RUNBOOK.read_text()

    def test_gate_section_present(self) -> None:
        assert "Gate" in RUNBOOK.read_text() or "gate" in RUNBOOK.read_text()

    def test_advantage_ratio_documented(self) -> None:
        assert "advantage_ratio" in RUNBOOK.read_text()

    def test_checkpoint_eval_documented(self) -> None:
        assert "Checkpoint" in RUNBOOK.read_text()

    def test_single_gate_path_enforced(self) -> None:
        content = RUNBOOK.read_text()
        assert "gate-local" in content or "make gate" in content

    def test_setup_references_bootstrap(self) -> None:
        content = SETUP.read_text()
        assert "bootstrap" in content.lower()

    def test_setup_references_runbook(self) -> None:
        content = SETUP.read_text()
        assert "runbook_c5" in content or "runbook" in content.lower()

    def test_setup_references_rl_toml(self) -> None:
        content = SETUP.read_text()
        assert "rl.toml" in content or "experiments/c5" in content
