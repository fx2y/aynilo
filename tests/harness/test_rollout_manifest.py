"""Tests: envs/manifest provenance model (C4.W4.T3)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from envs.manifest import build_run_manifest, manifest_hash, read_manifest, write_manifest


class TestBuildRunManifest:
    def test_required_fields_present(self) -> None:
        m = build_run_manifest(env_sha="e1", dataset_sha="d1", cfg_sha="c1")
        for key in (
            "env_sha",
            "dataset_sha",
            "cfg_sha",
            "verifiers_version",
            "git_sha",
            "harbor_version",
            "cwd",
            "sanitized_env",
        ):
            assert key in m, f"missing field: {key}"

    def test_env_sha_preserved(self) -> None:
        m = build_run_manifest(env_sha="abc123", dataset_sha="d", cfg_sha="c")
        assert m["env_sha"] == "abc123"

    def test_dataset_sha_preserved(self) -> None:
        m = build_run_manifest(env_sha="e", dataset_sha="ddd", cfg_sha="c")
        assert m["dataset_sha"] == "ddd"

    def test_cfg_sha_preserved(self) -> None:
        m = build_run_manifest(env_sha="e", dataset_sha="d", cfg_sha="cfg99")
        assert m["cfg_sha"] == "cfg99"

    def test_secrets_sanitized(self) -> None:
        m = build_run_manifest(
            env_sha="e",
            dataset_sha="d",
            cfg_sha="c",
            env_vars={"API_KEY": "secret", "HOME": "/home/user"},
        )
        assert m["sanitized_env"]["API_KEY"] == "***"
        assert m["sanitized_env"]["HOME"] == "/home/user"

    def test_cwd_stored(self) -> None:
        m = build_run_manifest(env_sha="e", dataset_sha="d", cfg_sha="c", cwd="/tmp/x")
        assert m["cwd"] == "/tmp/x"

    def test_extra_fields_merged(self) -> None:
        m = build_run_manifest(env_sha="e", dataset_sha="d", cfg_sha="c", extra={"custom": "val"})
        assert m["custom"] == "val"

    def test_no_env_vars_gives_empty_sanitized(self) -> None:
        m = build_run_manifest(env_sha="e", dataset_sha="d", cfg_sha="c")
        assert m["sanitized_env"] == {}


class TestManifestHash:
    def test_same_inputs_same_hash(self) -> None:
        # Patch git_sha and harbor_version for determinism
        with (
            patch("envs.manifest._git_sha", return_value="abc"),
            patch("envs.manifest._harbor_version", return_value="1.0"),
            patch("envs.manifest._verifiers_version", return_value="0.1"),
        ):
            m1 = build_run_manifest(env_sha="e", dataset_sha="d", cfg_sha="c", cwd="")
            m2 = build_run_manifest(env_sha="e", dataset_sha="d", cfg_sha="c", cwd="")
        assert manifest_hash(m1) == manifest_hash(m2)

    def test_different_env_sha_different_hash(self) -> None:
        with (
            patch("envs.manifest._git_sha", return_value="abc"),
            patch("envs.manifest._harbor_version", return_value="1.0"),
            patch("envs.manifest._verifiers_version", return_value="0.1"),
        ):
            m1 = build_run_manifest(env_sha="e1", dataset_sha="d", cfg_sha="c")
            m2 = build_run_manifest(env_sha="e2", dataset_sha="d", cfg_sha="c")
        assert manifest_hash(m1) != manifest_hash(m2)

    def test_hash_length_16(self) -> None:
        m = {"env_sha": "e", "dataset_sha": "d", "cfg_sha": "c"}
        h = manifest_hash(m)
        assert len(h) == 16
        assert all(c in "0123456789abcdef" for c in h)


class TestWriteReadManifest:
    def test_roundtrip(self, tmp_path: Path) -> None:
        m = {"env_sha": "e", "dataset_sha": "d", "cfg_sha": "c", "cwd": "/x"}
        p = tmp_path / "manifest.json"
        write_manifest(m, p)
        recovered = read_manifest(p)
        assert recovered == m

    def test_write_creates_parent_dirs(self, tmp_path: Path) -> None:
        p = tmp_path / "sub" / "dir" / "manifest.json"
        write_manifest({"x": 1}, p)
        assert p.exists()

    def test_write_returns_hash(self, tmp_path: Path) -> None:
        m = {"env_sha": "e", "dataset_sha": "d", "cfg_sha": "c"}
        p = tmp_path / "m.json"
        h = write_manifest(m, p)
        assert len(h) == 16

    def test_written_json_is_sorted(self, tmp_path: Path) -> None:
        m = {"z": 1, "a": 2}
        p = tmp_path / "m.json"
        write_manifest(m, p)
        raw = p.read_text()
        parsed = json.loads(raw)
        keys = list(parsed.keys())
        assert keys == sorted(keys)
