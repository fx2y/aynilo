"""Tests: loop_eval_train_eval.sh — arg parsing, dry-run, artifact emission (C4.W5.T2)."""

from __future__ import annotations

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parent.parent.parent / "jobs" / "loop_eval_train_eval.sh"


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd else None,
    )


class TestLoopScriptHelp:
    def test_help_exits_zero(self) -> None:
        r = _run("--help")
        assert r.returncode == 0

    def test_help_mentions_env(self) -> None:
        r = _run("--help")
        assert "--env" in r.stdout


class TestLoopScriptArgValidation:
    def test_missing_env_fails(self) -> None:
        r = _run("--cfg", "x.toml", "--model", "m")
        assert r.returncode != 0
        assert "--env required" in r.stderr

    def test_missing_cfg_fails(self) -> None:
        r = _run("--env", "myenv", "--model", "m")
        assert r.returncode != 0
        assert "--cfg required" in r.stderr

    def test_missing_model_fails(self) -> None:
        r = _run("--env", "myenv", "--cfg", "x.toml")
        assert r.returncode != 0
        assert "--model" in r.stderr

    def test_unknown_arg_fails(self) -> None:
        r = _run("--bogus")
        assert r.returncode != 0

    def test_no_args_fails(self) -> None:
        r = _run()
        assert r.returncode != 0

    def test_missing_cfg_file_fails(self, tmp_path: Path) -> None:
        missing = tmp_path / "nope.toml"
        r = _run("--env", "myenv", "--cfg", str(missing), "--model", "m", "--dry-run")
        assert r.returncode != 0


class TestLoopScriptDryRun:
    def test_dry_run_exits_zero(self, tmp_path: Path) -> None:
        out = tmp_path / "loop_out"
        r = _run(
            "--env",
            "aynilo-bridge",
            "--cfg",
            "env_args.toml",
            "--model",
            "gpt-test",
            "--out-dir",
            str(out),
            "--dry-run",
        )
        assert r.returncode == 0, r.stderr

    def test_dry_run_creates_out_dir(self, tmp_path: Path) -> None:
        out = tmp_path / "loop_out"
        _run(
            "--env",
            "aynilo-bridge",
            "--cfg",
            "env_args.toml",
            "--model",
            "gpt-test",
            "--out-dir",
            str(out),
            "--dry-run",
        )
        assert out.is_dir()

    def test_dry_run_emits_args_digest(self, tmp_path: Path) -> None:
        out = tmp_path / "loop_out"
        _run(
            "--env",
            "aynilo-bridge",
            "--cfg",
            "env_args.toml",
            "--model",
            "gpt-test",
            "--out-dir",
            str(out),
            "--dry-run",
        )
        digest_file = out / "args_digest.txt"
        assert digest_file.exists(), "args_digest.txt must be emitted"
        digest = digest_file.read_text().strip()
        assert len(digest) == 16, f"expected 16-char digest, got {digest!r}"

    def test_dry_run_digest_stable(self, tmp_path: Path) -> None:
        """Same args → same digest (determinism proof, C4.W5.T2 done_criteria)."""
        args = [
            "--env",
            "aynilo-bridge",
            "--cfg",
            "env_args.toml",
            "--model",
            "gpt-test",
            "--n",
            "20",
            "--dry-run",
        ]
        out1 = tmp_path / "run1"
        out2 = tmp_path / "run2"
        _run(*args, "--out-dir", str(out1))
        _run(*args, "--out-dir", str(out2))
        d1 = (out1 / "args_digest.txt").read_text().strip()
        d2 = (out2 / "args_digest.txt").read_text().strip()
        assert d1 == d2

    def test_dry_run_different_n_different_digest(self, tmp_path: Path) -> None:
        cfg = tmp_path / "env_args.toml"
        cfg.write_text("[env.args]\nseed=0\nmax_turns=10\ntimeout_s=120\ntool_budget=64\n")
        out1 = tmp_path / "run1"
        out2 = tmp_path / "run2"
        _run(
            "--env",
            "e",
            "--cfg",
            str(cfg),
            "--model",
            "m",
            "--n",
            "10",
            "--out-dir",
            str(out1),
            "--dry-run",
        )
        _run(
            "--env",
            "e",
            "--cfg",
            str(cfg),
            "--model",
            "m",
            "--n",
            "99",
            "--out-dir",
            str(out2),
            "--dry-run",
        )
        d1 = (out1 / "args_digest.txt").read_text().strip()
        d2 = (out2 / "args_digest.txt").read_text().strip()
        assert d1 != d2

    def test_dry_run_cfg_content_change_changes_digest(self, tmp_path: Path) -> None:
        cfg = tmp_path / "env_args.toml"
        cfg.write_text("[env.args]\nseed=0\nmax_turns=10\ntimeout_s=120\ntool_budget=64\n")
        out1 = tmp_path / "run1"
        out2 = tmp_path / "run2"
        _run(
            "--env",
            "e",
            "--cfg",
            str(cfg),
            "--model",
            "m",
            "--out-dir",
            str(out1),
            "--dry-run",
        )
        cfg.write_text("[env.args]\nseed=1\nmax_turns=10\ntimeout_s=120\ntool_budget=64\n")
        _run(
            "--env",
            "e",
            "--cfg",
            str(cfg),
            "--model",
            "m",
            "--out-dir",
            str(out2),
            "--dry-run",
        )
        d1 = (out1 / "args_digest.txt").read_text().strip()
        d2 = (out2 / "args_digest.txt").read_text().strip()
        assert d1 != d2

    def test_dry_run_echoes_vf_eval(self, tmp_path: Path) -> None:
        out = tmp_path / "loop_out"
        r = _run(
            "--env",
            "aynilo-bridge",
            "--cfg",
            "env_args.toml",
            "--model",
            "gpt-test",
            "--out-dir",
            str(out),
            "--dry-run",
        )
        assert "vf-eval" in r.stdout

    def test_dry_run_echoes_rl(self, tmp_path: Path) -> None:
        out = tmp_path / "loop_out"
        r = _run(
            "--env",
            "aynilo-bridge",
            "--cfg",
            "env_args.toml",
            "--model",
            "gpt-test",
            "--out-dir",
            str(out),
            "--dry-run",
        )
        assert "rl" in r.stdout

    def test_dry_run_mentions_loop_done(self, tmp_path: Path) -> None:
        out = tmp_path / "loop_out"
        r = _run(
            "--env",
            "aynilo-bridge",
            "--cfg",
            "env_args.toml",
            "--model",
            "gpt-test",
            "--out-dir",
            str(out),
            "--dry-run",
        )
        assert "LOOP DONE" in r.stdout
