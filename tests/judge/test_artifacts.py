"""Tests: judge/artifacts.py - tail_log, write_repro, collect_judge_artifacts."""

from __future__ import annotations

from pathlib import Path

from judge.artifacts import collect_judge_artifacts, tail_log, write_repro


class TestTailLog:
    def test_missing_file(self, tmp_path: Path) -> None:
        assert tail_log(tmp_path / "absent.log") == ""

    def test_returns_last_n_lines(self, tmp_path: Path) -> None:
        log = tmp_path / "out.log"
        log.write_text("\n".join(str(i) for i in range(500)))
        tail = tail_log(log, n=10)
        lines = tail.splitlines()
        assert len(lines) == 10
        assert lines[-1] == "499"

    def test_fewer_than_n_lines(self, tmp_path: Path) -> None:
        log = tmp_path / "out.log"
        log.write_text("a\nb\nc")
        assert tail_log(log, n=200) == "a\nb\nc"

    def test_empty_file(self, tmp_path: Path) -> None:
        log = tmp_path / "out.log"
        log.write_text("")
        assert tail_log(log, n=10) == ""


class TestWriteRepro:
    def test_creates_repro_sh(self, tmp_path: Path) -> None:
        path = write_repro(tmp_path, ["pytest", "-q"], {"MY_VAR": "val"})
        assert path.name == "repro.sh"
        content = path.read_text()
        assert "pytest" in content
        assert "MY_VAR" in content

    def test_no_env(self, tmp_path: Path) -> None:
        path = write_repro(tmp_path, ["bash", "run-tests.sh"], {})
        content = path.read_text()
        assert "bash run-tests.sh" in content

    def test_creates_parent_dirs(self, tmp_path: Path) -> None:
        out = tmp_path / "nested" / "dir"
        write_repro(out, ["echo", "hi"], {})
        assert (out / "repro.sh").exists()


class TestCollectJudgeArtifacts:
    def test_stdout_stderr_tailed(self, tmp_path: Path) -> None:
        refs = collect_judge_artifacts(
            tmp_path,
            tmp_path / "artifacts",
            stdout="out\n" * 300,
            stderr="err\n" * 300,
        )
        assert "stdout_tail" in refs
        assert "stderr_tail" in refs

    def test_no_output_no_refs(self, tmp_path: Path) -> None:
        refs = collect_judge_artifacts(tmp_path, tmp_path / "artifacts")
        assert refs == {}

    def test_junit_ref_when_present(self, tmp_path: Path) -> None:
        arts = tmp_path / "artifacts"
        arts.mkdir()
        (arts / "junit.xml").write_text("<testsuites/>")
        refs = collect_judge_artifacts(tmp_path, arts, stdout="x")
        assert "junit_ref" in refs

    def test_repro_included_with_cmd(self, tmp_path: Path) -> None:
        refs = collect_judge_artifacts(
            tmp_path,
            tmp_path / "artifacts",
            stdout="x",
            cmd=["bash", "run-tests.sh"],
        )
        assert "repro_ref" in refs

    def test_refs_are_hex_strings(self, tmp_path: Path) -> None:
        refs = collect_judge_artifacts(
            tmp_path,
            tmp_path / "artifacts",
            stdout="hello",
            stderr="world",
        )
        for val in refs.values():
            assert isinstance(val, str)
            assert len(val) == 64  # sha256 hex
