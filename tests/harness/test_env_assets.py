"""Tests: envs/assets.py — provenance mapper (C4.W2.T2)."""

from __future__ import annotations

from envs.assets import attach_provenance, build_provenance

_META = {
    "run_id": "run001",
    "dataset_ref": "tb/v2",
    "agent_id": "agent-1",
    "model_id": "m1",
    "seed": 0,
    "cwd": "/workspace",
    "harbor_version": "0.1.45",
    "sanitized_env": {"HOME": "/root", "API_KEY": "***"},
    "image_refs": ["img:sha256:abc"],
    "task_refs": ["task-001"],
}


class TestBuildProvenance:
    def test_cwd_present(self) -> None:
        p = build_provenance(_META)
        assert p["cwd"] == "/workspace"

    def test_harbor_version_present(self) -> None:
        p = build_provenance(_META)
        assert p["harbor_version"] == "0.1.45"

    def test_image_refs_present(self) -> None:
        p = build_provenance(_META)
        assert p["image_refs"] == ["img:sha256:abc"]

    def test_task_refs_present(self) -> None:
        p = build_provenance(_META)
        assert p["task_refs"] == ["task-001"]

    def test_sanitized_env_no_secrets(self) -> None:
        meta = {**_META, "sanitized_env": {"SECRET_KEY": "realval", "HOME": "/root"}}
        p = build_provenance(meta)
        for v in p["sanitized_env"].values():
            assert v != "realval", "secret must be redacted"

    def test_provenance_hash_present(self) -> None:
        p = build_provenance(_META)
        assert "provenance_hash" in p
        assert len(p["provenance_hash"]) == 16

    def test_provenance_hash_deterministic(self) -> None:
        p1 = build_provenance(_META)
        p2 = build_provenance(_META)
        assert p1["provenance_hash"] == p2["provenance_hash"]

    def test_provenance_hash_changes_with_content(self) -> None:
        meta2 = {**_META, "harbor_version": "0.1.99"}
        p1 = build_provenance(_META)
        p2 = build_provenance(meta2)
        assert p1["provenance_hash"] != p2["provenance_hash"]

    def test_missing_fields_default_to_empty(self) -> None:
        p = build_provenance({})
        assert p["cwd"] == ""
        assert p["harbor_version"] == "unknown"
        assert p["image_refs"] == []
        assert p["task_refs"] == []
        assert p["sanitized_env"] == {}

    def test_all_required_keys(self) -> None:
        p = build_provenance(_META)
        for k in (
            "cwd",
            "harbor_version",
            "sanitized_env",
            "image_refs",
            "task_refs",
            "provenance_hash",
        ):
            assert k in p, f"missing key: {k}"


class TestAttachProvenance:
    def test_provenance_key_added(self) -> None:
        example = {"ex_id": "ex/001", "task_id": "t1"}
        out = attach_provenance(example, _META)
        assert "provenance" in out

    def test_original_fields_preserved(self) -> None:
        example = {"ex_id": "ex/001", "task_id": "t1"}
        out = attach_provenance(example, _META)
        assert out["ex_id"] == "ex/001"
        assert out["task_id"] == "t1"

    def test_non_destructive(self) -> None:
        example = {"ex_id": "ex/001"}
        out = attach_provenance(example, _META)
        assert "provenance" not in example  # original unchanged
        assert "provenance" in out

    def test_provenance_has_hash(self) -> None:
        example = {"ex_id": "ex/001"}
        out = attach_provenance(example, _META)
        assert "provenance_hash" in out["provenance"]
