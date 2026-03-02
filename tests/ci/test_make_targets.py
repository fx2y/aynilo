"""Tests: Makefile gate targets exist and produce correct behavior (C5.W4.T3).

Validates that 'make gate' and 'make gate-local' targets:
1. Are defined in Makefile
2. Run the same script (metric_gate.py) as CI
3. Local gate decision matches CI on same inputs
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

MAKEFILE = Path(__file__).parent.parent.parent / "Makefile"
GATE = Path(__file__).parent.parent.parent / "tools" / "metric_gate.py"
OPS_UI_LIVE_ENV = Path(__file__).parent.parent.parent / "apps" / "ops-ui" / ".env.live.example"


class TestMakefileTargetsDefined:
    def test_gate_target_exists(self) -> None:
        content = MAKEFILE.read_text()
        assert "gate" in content, "Makefile must define 'gate' target"

    def test_gate_local_target_exists(self) -> None:
        content = MAKEFILE.read_text()
        assert "gate-local" in content, "Makefile must define 'gate-local' target"

    def test_metric_gate_referenced_in_makefile(self) -> None:
        content = MAKEFILE.read_text()
        assert "metric_gate" in content, "Makefile gate target must reference metric_gate.py"

    def test_ci_target_exists(self) -> None:
        content = MAKEFILE.read_text()
        assert "ci:" in content, "Makefile must define 'ci' target"

    def test_c7_gate_target_exists(self) -> None:
        content = MAKEFILE.read_text()
        assert "c7-gate:" in content, "Makefile must define 'c7-gate' target"

    def test_c6_gate_target_exists(self) -> None:
        content = MAKEFILE.read_text()
        assert "c6-gate:" in content, "Makefile must define 'c6-gate' target"

    def test_c6_gate_runs_e2e_by_default(self) -> None:
        content = MAKEFILE.read_text()
        assert "pnpm test:e2e" in content
        assert 'if [ "$(E2E)" = "1" ]' not in content

    def test_c6_live_gate_target_exists(self) -> None:
        content = MAKEFILE.read_text()
        assert "c6-live-gate:" in content, "Makefile must define 'c6-live-gate' target"

    def test_c6_live_gate_reuses_static_gate_and_wrapper(self) -> None:
        content = MAKEFILE.read_text()
        assert "$(MAKE) c6-gate" in content
        assert "bash tools/c6_live_gate.sh" in content

    def test_ops_ui_live_env_template_exists(self) -> None:
        assert OPS_UI_LIVE_ENV.exists()

    def test_c7_gate_reuses_gate_local_path(self) -> None:
        content = MAKEFILE.read_text()
        assert "c7-gate" in content
        assert "gate-local" in content

    def test_tutorial_targets_exist(self) -> None:
        content = MAKEFILE.read_text()
        assert "tutorial-check" in content
        assert "tutorial-signoff" in content

    def test_ci_target_is_phony(self) -> None:
        content = MAKEFILE.read_text()
        phony_lines = [line for line in content.splitlines() if line.startswith(".PHONY:")]
        assert phony_lines
        assert " ci" in f" {phony_lines[0]}"
        assert " tutorial-check" in f" {phony_lines[0]}"
        assert " tutorial-signoff" in f" {phony_lines[0]}"

    def test_make_ci_not_shadowed_by_ci_dir(self) -> None:
        r = subprocess.run(
            ["make", "ci", "-n"],
            capture_output=True,
            text=True,
            cwd=MAKEFILE.parent,
        )
        assert r.returncode == 0
        assert "up to date" not in r.stdout
        assert "ruff" in r.stdout


class TestGateLocalMatchesCI:
    """Developer local gate decision matches CI on same inputs (done_criteria)."""

    def _gate(
        self, new: dict, baseline: dict, tmp_path: Path, extra: list[str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        tmp_path.mkdir(parents=True, exist_ok=True)
        new_f = tmp_path / "new.json"
        base_f = tmp_path / "base.json"
        new_f.write_text(json.dumps(new))
        base_f.write_text(json.dumps(baseline))
        return subprocess.run(
            [sys.executable, str(GATE), str(new_f), str(base_f), *(extra or [])],
            capture_output=True,
            text=True,
        )

    def test_pass_decision_reproducible(self, tmp_path: Path) -> None:
        report = {"score": 0.80, "cost_usd": 1.0}
        baseline = {"score": 0.75, "cost_usd": 1.0}
        r1 = self._gate(report, baseline, tmp_path / "r1")
        r2 = self._gate(report, baseline, tmp_path / "r2")
        assert r1.returncode == r2.returncode == 0

    def test_fail_decision_reproducible(self, tmp_path: Path) -> None:
        report = {"score": 0.50}
        baseline = {"score": 0.80}
        r1 = self._gate(report, baseline, tmp_path / "r1")
        r2 = self._gate(report, baseline, tmp_path / "r2")
        assert r1.returncode == r2.returncode == 1

    def test_diff_output_deterministic(self, tmp_path: Path) -> None:
        report = {"score": 0.80}
        baseline = {"score": 0.75}
        out1 = tmp_path / "d1.json"
        out2 = tmp_path / "d2.json"
        self._gate(report, baseline, tmp_path / "r1", ["--out", str(out1)])
        self._gate(report, baseline, tmp_path / "r2", ["--out", str(out2)])
        assert json.loads(out1.read_text()) == json.loads(out2.read_text())
