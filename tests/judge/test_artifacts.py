"""Tests: judge/artifacts.py - tail_log, write_repro, collect_judge_artifacts, ArtifactStore."""

from __future__ import annotations

from pathlib import Path

from judge.artifact_store import ArtifactStore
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

    # C3.W2.T4: routing through content-addressed store
    def test_artifact_store_receives_blobs(self, tmp_path: Path) -> None:
        store = ArtifactStore(tmp_path / "cas")
        refs = collect_judge_artifacts(
            tmp_path,
            tmp_path / "artifacts",
            stdout="hello world",
            stderr="error output",
            artifact_store=store,
        )
        for digest in refs.values():
            assert store.contains(digest), f"ArtifactStore missing digest {digest!r}"

    def test_artifact_store_get_roundtrip(self, tmp_path: Path) -> None:
        store = ArtifactStore(tmp_path / "cas")
        content = b"test artifact content"
        digest = store.put(content)
        assert store.get(digest) == content
        assert store.contains(digest)

    def test_artifact_store_idempotent_put(self, tmp_path: Path) -> None:
        store = ArtifactStore(tmp_path / "cas")
        content = b"same content twice"
        d1 = store.put(content)
        d2 = store.put(content)
        assert d1 == d2


class TestArtifactStore:
    def test_put_and_get(self, tmp_path: Path) -> None:
        store = ArtifactStore(tmp_path)
        data = b"hello artifact"
        digest = store.put(data)
        assert len(digest) == 64
        assert store.get(digest) == data

    def test_contains_after_put(self, tmp_path: Path) -> None:
        store = ArtifactStore(tmp_path)
        digest = store.put(b"x")
        assert store.contains(digest)

    def test_not_contains_before_put(self, tmp_path: Path) -> None:
        store = ArtifactStore(tmp_path)
        assert not store.contains("a" * 64)

    def test_sharded_layout(self, tmp_path: Path) -> None:
        store = ArtifactStore(tmp_path)
        digest = store.put(b"sharding test")
        assert (tmp_path / digest[:2] / digest).exists()

    def test_get_missing_raises(self, tmp_path: Path) -> None:
        store = ArtifactStore(tmp_path)
        import pytest

        with pytest.raises(FileNotFoundError):
            store.get("b" * 64)
