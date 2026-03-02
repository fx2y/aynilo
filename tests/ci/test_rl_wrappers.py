"""Tests: rl_run.sh + rl_split.sh wrappers (C5.W1.T2)."""

from __future__ import annotations

import subprocess
from pathlib import Path

_REPO = Path(__file__).parent.parent.parent
_RL_RUN = _REPO / "jobs" / "rl_run.sh"
_RL_SPLIT = _REPO / "jobs" / "rl_split.sh"
_DEFAULT_CFG = _REPO / "experiments" / "c5" / "rl.toml"


def _run(script: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(script), *args],
        capture_output=True,
        text=True,
        cwd=str(_REPO),
    )


class TestRlRunScript:
    def test_script_exists(self) -> None:
        assert _RL_RUN.exists()

    def test_help_exits_zero(self) -> None:
        r = _run(_RL_RUN, ["--help"])
        assert r.returncode == 0

    def test_dry_run_default_cfg(self) -> None:
        r = _run(_RL_RUN, ["--dry-run"])
        assert r.returncode == 0
        assert "DRY_RUN" in r.stdout

    def test_dry_run_emits_cfg_digest(self) -> None:
        r = _run(_RL_RUN, ["--dry-run"])
        assert "cfg_digest=" in r.stdout

    def test_dry_run_custom_cfg(self, tmp_path: Path) -> None:
        cfg = tmp_path / "custom.toml"
        cfg.write_text("[model]\nid = 'test'")
        r = _run(_RL_RUN, ["--cfg", str(cfg), "--dry-run"])
        assert r.returncode == 0

    def test_missing_cfg_fails(self, tmp_path: Path) -> None:
        r = _run(_RL_RUN, ["--cfg", str(tmp_path / "nope.toml")])
        assert r.returncode == 1
        assert "not found" in r.stderr

    def test_unknown_arg_fails(self) -> None:
        r = _run(_RL_RUN, ["--bogus-flag"])
        assert r.returncode == 1
        assert "unknown arg" in r.stderr

    def test_dry_run_shows_uv_run_rl(self) -> None:
        r = _run(_RL_RUN, ["--dry-run"])
        assert "uv run rl" in r.stdout

    def test_dry_run_includes_cfg_path(self) -> None:
        r = _run(_RL_RUN, ["--dry-run"])
        assert "rl.toml" in r.stdout

    def test_digest_deterministic(self) -> None:
        r1 = _run(_RL_RUN, ["--dry-run"])
        r2 = _run(_RL_RUN, ["--dry-run"])
        # Both emit same digest for same cfg
        digest1 = next(ln for ln in r1.stdout.splitlines() if ln.startswith("cfg_digest="))
        digest2 = next(ln for ln in r2.stdout.splitlines() if ln.startswith("cfg_digest="))
        assert digest1 == digest2

    def test_override_changes_digest(self, tmp_path: Path) -> None:
        ov = tmp_path / "override.toml"
        ov.write_text("[training]\nmax_steps = 2\n")
        base = _run(_RL_RUN, ["--dry-run"])
        with_ov = _run(_RL_RUN, ["--dry-run", "--override", str(ov)])
        d_base = next(ln for ln in base.stdout.splitlines() if ln.startswith("cfg_digest="))
        d_ov = next(ln for ln in with_ov.stdout.splitlines() if ln.startswith("cfg_digest="))
        assert d_base != d_ov

    def test_missing_override_fails(self, tmp_path: Path) -> None:
        missing = tmp_path / "missing.toml"
        r = _run(_RL_RUN, ["--dry-run", "--override", str(missing)])
        assert r.returncode == 1
        assert "override not found" in r.stderr


class TestRlSplitScript:
    def test_script_exists(self) -> None:
        assert _RL_SPLIT.exists()

    def test_help_exits_zero(self) -> None:
        r = _run(_RL_SPLIT, ["--help"])
        assert r.returncode == 0

    def test_dry_run_default_cfg(self) -> None:
        r = _run(_RL_SPLIT, ["--dry-run"])
        assert r.returncode == 0

    def test_dry_run_emits_cfg_digest(self) -> None:
        r = _run(_RL_SPLIT, ["--dry-run"])
        assert "cfg_digest=" in r.stdout

    def test_dry_run_shows_all_three_commands(self) -> None:
        r = _run(_RL_SPLIT, ["--dry-run"])
        assert "trainer" in r.stdout
        assert "inference" in r.stdout
        assert "orchestrator" in r.stdout

    def test_missing_cfg_fails(self, tmp_path: Path) -> None:
        r = _run(_RL_SPLIT, ["--cfg", str(tmp_path / "nope.toml")])
        assert r.returncode == 1
        assert "not found" in r.stderr

    def test_unknown_arg_fails(self) -> None:
        r = _run(_RL_SPLIT, ["--bogus-flag"])
        assert r.returncode == 1

    def test_dry_run_digest_deterministic(self) -> None:
        r1 = _run(_RL_SPLIT, ["--dry-run"])
        r2 = _run(_RL_SPLIT, ["--dry-run"])
        d1 = next(ln for ln in r1.stdout.splitlines() if ln.startswith("cfg_digest="))
        d2 = next(ln for ln in r2.stdout.splitlines() if ln.startswith("cfg_digest="))
        assert d1 == d2

    def test_same_cfg_same_digest_as_rl_run(self) -> None:
        r_run = _run(_RL_RUN, ["--dry-run"])
        r_split = _run(_RL_SPLIT, ["--dry-run"])
        d_run = next(ln for ln in r_run.stdout.splitlines() if ln.startswith("cfg_digest="))
        d_split = next(ln for ln in r_split.stdout.splitlines() if ln.startswith("cfg_digest="))
        assert d_run == d_split

    def test_same_overrides_same_digest_as_rl_run(self, tmp_path: Path) -> None:
        ov = tmp_path / "override.toml"
        ov.write_text("[training]\nmax_steps = 3\n")
        r_run = _run(_RL_RUN, ["--dry-run", "--override", str(ov)])
        r_split = _run(_RL_SPLIT, ["--dry-run", "--override", str(ov)])
        d_run = next(ln for ln in r_run.stdout.splitlines() if ln.startswith("cfg_digest="))
        d_split = next(ln for ln in r_split.stdout.splitlines() if ln.startswith("cfg_digest="))
        assert d_run == d_split

    def test_missing_override_fails(self, tmp_path: Path) -> None:
        missing = tmp_path / "missing.toml"
        r = _run(_RL_SPLIT, ["--dry-run", "--override", str(missing)])
        assert r.returncode == 1
        assert "override not found" in r.stderr


# ── C7.W7.T5 + T6: export manifest integration in rl_run.sh ──────────────────


class TestRlRunExportManifest:
    def test_export_manifest_flag_accepted(self, tmp_path: Path) -> None:
        """--export-manifest accepted without error when manifest exists."""
        manifest = tmp_path / "manifest.json"
        manifest.write_text('{"shards": [], "format": "jsonl", "version": "1"}')
        r = _run(_RL_RUN, ["--dry-run", "--export-manifest", str(manifest)])
        assert r.returncode == 0

    def test_export_manifest_emits_export_manifest_line(self, tmp_path: Path) -> None:
        manifest = tmp_path / "manifest.json"
        manifest.write_text('{"shards": [], "format": "jsonl", "version": "1"}')
        r = _run(_RL_RUN, ["--dry-run", "--export-manifest", str(manifest)])
        assert r.returncode == 0
        assert "export_manifest=" in r.stdout

    def test_export_manifest_emits_export_digest(self, tmp_path: Path) -> None:
        manifest = tmp_path / "manifest.json"
        manifest.write_text('{"shards": [], "format": "jsonl", "version": "1"}')
        r = _run(_RL_RUN, ["--dry-run", "--export-manifest", str(manifest)])
        assert "export_digest=" in r.stdout

    def test_export_manifest_emits_shard_count(self, tmp_path: Path) -> None:
        import json

        manifest = tmp_path / "manifest.json"
        shards = ["a" * 64, "b" * 64]
        manifest.write_text(json.dumps({"shards": shards}))
        r = _run(_RL_RUN, ["--dry-run", "--export-manifest", str(manifest)])
        assert "export_shards=2" in r.stdout

    def test_export_manifest_emits_env_id_when_present(self, tmp_path: Path) -> None:
        manifest = tmp_path / "manifest.json"
        manifest.write_text('{"shards": [], "env_id": "primeintellect/aynilo-bridge"}')
        r = _run(_RL_RUN, ["--dry-run", "--export-manifest", str(manifest)])
        assert "export_env_id=primeintellect/aynilo-bridge" in r.stdout

    def test_missing_export_manifest_fails(self, tmp_path: Path) -> None:
        r = _run(_RL_RUN, ["--dry-run", "--export-manifest", str(tmp_path / "nope.json")])
        assert r.returncode == 1
        assert "not found" in r.stderr

    def test_export_digest_deterministic(self, tmp_path: Path) -> None:
        """Same manifest => same export_digest (C7.W7.T6 audit stability)."""
        manifest = tmp_path / "manifest.json"
        manifest.write_text('{"shards": [], "format": "jsonl", "version": "1"}')
        r1 = _run(_RL_RUN, ["--dry-run", "--export-manifest", str(manifest)])
        r2 = _run(_RL_RUN, ["--dry-run", "--export-manifest", str(manifest)])
        d1 = next(ln for ln in r1.stdout.splitlines() if ln.startswith("export_digest="))
        d2 = next(ln for ln in r2.stdout.splitlines() if ln.startswith("export_digest="))
        assert d1 == d2
