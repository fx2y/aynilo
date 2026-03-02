"""Tests for C6 live no-mock env preflight."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).parent.parent.parent / "tools" / "c6_live_preflight.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("c6_live_preflight", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TestC6LivePreflight:
    def test_require_env_fails_closed(self, monkeypatch: pytest.MonkeyPatch) -> None:
        mod = _load()
        for name in mod.REQUIRED_ENV:
            monkeypatch.delenv(name, raising=False)

        with pytest.raises(ValueError, match="missing required env"):
            mod._require_env()

    def test_require_env_loads_all_values(self, monkeypatch: pytest.MonkeyPatch) -> None:
        mod = _load()
        values = {
            "C6_LIVE_RUNS_API": "https://runs.example.com/",
            "C6_LIVE_RUNS_API_TOKEN": "secret",
            "C6_LIVE_RUN_ID": "run-1",
            "C6_LIVE_TRACE_ID": "trace-1",
            "C6_LIVE_BASE_RUN_ID": "run-base",
            "C6_LIVE_CAND_RUN_ID": "run-cand",
        }
        for key, value in values.items():
            monkeypatch.setenv(key, value)

        env = mod._require_env()
        assert env.runs_api == "https://runs.example.com"
        assert env.runs_api_token == "secret"
        assert env.run_id == "run-1"
        assert env.trace_id == "trace-1"
        assert env.base_run_id == "run-base"
        assert env.cand_run_id == "run-cand"

    def test_contract_checks_accept_minimal_valid_payloads(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        mod = _load()
        env = mod.LiveEnv(
            runs_api="https://runs.example.com",
            runs_api_token="secret",
            run_id="run-1",
            trace_id="trace-1",
            base_run_id="run-base",
            cand_run_id="run-cand",
        )

        fixtures = {
            "/runs?limit=1&sort=desc": {"items": [], "next_cursor": None},
            "/runs/run-1": {"run_id": "run-1", "trace_id": "trace-1", "steps": []},
            "/traces/trace-1": {"trace_id": "trace-1", "run_id": "run-1", "steps": []},
            "/compare?base=run-base&cand=run-cand&changed_only=true": {
                "base_run_id": "run-base",
                "cand_run_id": "run-cand",
                "delta_score": 0.0,
                "tasks": [],
            },
            "/leaderboard?limit=5&sort_by=score": {"items": []},
        }

        def fake_fetch(_env: object, path: str) -> object:
            return fixtures[path]

        monkeypatch.setattr(mod, "_fetch_json", fake_fetch)
        mod._check_runs_list(env)
        mod._check_run_detail(env)
        mod._check_trace_detail(env)
        mod._check_compare(env)
        mod._check_leaderboard(env)

    def test_main_returns_nonzero_when_env_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        mod = _load()
        for name in mod.REQUIRED_ENV:
            monkeypatch.delenv(name, raising=False)

        assert mod.main() == 1
