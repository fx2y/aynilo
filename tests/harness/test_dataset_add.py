"""Tests: dataset_add CLI (C7.W3.T2-T6)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from contracts.dataset_registry import DatasetRegistry, DatasetRegistryEntry, load_registry
from contracts.task_metadata import MetricDef
from tools.dataset_add import (
    add_dataset_entry,
    bump_version,
    parse_version,
    smoke_dataset_registry,
    validate_metric_defs,
    validate_task_entry,
)


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "tools.dataset_add", *args],
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).parent.parent.parent),
    )


def _make_task(tmp_path: Path) -> Path:
    task = tmp_path / "tasks" / "foo"
    task.mkdir(parents=True)
    (task / "task.yaml").write_text("id: foo\nprompt: p\ntimeout_s: 30\n")
    (task / "metadata.json").write_text(json.dumps({"name": "foo"}))
    return task


# ── Version helpers (C7.W3.T6) ───────────────────────────────────────────────


class TestVersionHelpers:
    def test_parse_major_minor(self) -> None:
        assert parse_version("1.2") == (1, 2, 0)

    def test_parse_major_minor_patch(self) -> None:
        assert parse_version("1.2.3") == (1, 2, 3)

    def test_invalid_version_raises(self) -> None:
        with pytest.raises(ValueError, match="Invalid version"):
            parse_version("abc")

    def test_bump_patch(self) -> None:
        assert bump_version("1.0", "patch") == "1.0.1"

    def test_bump_patch_with_existing_patch(self) -> None:
        assert bump_version("1.0.2", "patch") == "1.0.3"

    def test_bump_minor(self) -> None:
        assert bump_version("1.0", "minor") == "1.1"
        assert bump_version("1.3.5", "minor") == "1.4"

    def test_bump_major(self) -> None:
        assert bump_version("1.5.3", "major") == "2.0"

    def test_bump_unknown_kind_raises(self) -> None:
        with pytest.raises(ValueError, match="Unknown bump kind"):
            bump_version("1.0", "bogus")

    def test_bump_is_deterministic(self) -> None:
        assert bump_version("1.0", "patch") == bump_version("1.0", "patch")


# ── Semantic validation (C7.W3.T3) ───────────────────────────────────────────


class TestValidateTaskEntry:
    def test_valid_new_entry(self, tmp_path: Path) -> None:
        task = tmp_path / "task"
        task.mkdir()
        errors = validate_task_entry(str(task), "my-dataset", "1.0")
        assert errors == []

    def test_missing_task_path_fails(self, tmp_path: Path) -> None:
        errors = validate_task_entry(str(tmp_path / "nope"), "ds", "1.0")
        assert any("does not exist" in e for e in errors)

    def test_skip_task_path_check(self, tmp_path: Path) -> None:
        errors = validate_task_entry(str(tmp_path / "nope"), "ds", "1.0", check_task_path=False)
        assert errors == []

    def test_invalid_version_fails(self, tmp_path: Path) -> None:
        task = tmp_path / "task"
        task.mkdir()
        errors = validate_task_entry(str(task), "ds", "bad-ver")
        assert any("version" in e.lower() or "Invalid" in e for e in errors)

    def test_duplicate_task_fails(self, tmp_path: Path) -> None:
        task = tmp_path / "task"
        task.mkdir()
        registry = DatasetRegistry(
            entries=[DatasetRegistryEntry(name="ds", version="1.0", tasks=[str(task)])]
        )
        errors = validate_task_entry(str(task), "ds", "1.0", registry=registry)
        assert any("already in dataset" in e for e in errors)


class TestValidateMetricDefs:
    def test_valid_metrics_pass(self) -> None:
        metrics = [
            MetricDef(name="pass_rate", type="mean", field="pass"),
            MetricDef(name="cost", type="sum", field="cost_usd"),
        ]
        assert validate_metric_defs(metrics) == []

    def test_invalid_field_name_fails(self) -> None:
        errors = validate_metric_defs([MetricDef(name="m", type="mean", field="123bad")])
        assert any("invalid field name" in e for e in errors)

    def test_duplicate_metric_name_fails(self) -> None:
        metrics = [
            MetricDef(name="dup", type="mean", field="a"),
            MetricDef(name="dup", type="mean", field="b"),
        ]
        errors = validate_metric_defs(metrics)
        assert any("duplicate" in e for e in errors)

    def test_field_not_in_sample_row_fails(self) -> None:
        metrics = [MetricDef(name="m", type="mean", field="missing_key")]
        errors = validate_metric_defs(metrics, sample_row={"pass": 1, "cost": 0.1})
        assert any("not in sample_row" in e for e in errors)

    def test_valid_field_in_sample_row_passes(self) -> None:
        metrics = [MetricDef(name="m", type="mean", field="pass")]
        errors = validate_metric_defs(metrics, sample_row={"pass": 1})
        assert errors == []


# ── add_dataset_entry (C7.W3.T2) ─────────────────────────────────────────────


class TestAddDatasetEntry:
    def test_creates_new_registry_if_absent(self, tmp_path: Path) -> None:
        task = _make_task(tmp_path)
        registry_path = tmp_path / "registry.json"
        updated = add_dataset_entry(registry_path, str(task), "my-ds", "1.0")
        assert updated.get_entry("my-ds") is not None

    def test_adds_task_to_existing_entry(self, tmp_path: Path) -> None:
        task1 = tmp_path / "t1"
        task1.mkdir()
        task2 = tmp_path / "t2"
        task2.mkdir()
        registry_path = tmp_path / "r.json"
        add_dataset_entry(registry_path, str(task1), "ds", "1.0")
        # Must save before second add
        from contracts.dataset_registry import save_registry

        r1 = add_dataset_entry(registry_path, str(task1), "ds", "1.0")
        save_registry(r1, registry_path)
        r2 = add_dataset_entry(registry_path, str(task2), "ds", "1.0")
        entry = r2.get_entry("ds")
        assert entry is not None
        assert str(task2) in entry.tasks

    def test_sorted_tasks_deterministic(self, tmp_path: Path) -> None:
        t_a = tmp_path / "aaa"
        t_a.mkdir()
        t_b = tmp_path / "bbb"
        t_b.mkdir()
        registry_path = tmp_path / "r.json"
        from contracts.dataset_registry import save_registry

        r1 = add_dataset_entry(registry_path, str(t_b), "ds", "1.0")
        save_registry(r1, registry_path)
        r2 = add_dataset_entry(registry_path, str(t_a), "ds", "1.0")
        entry = r2.get_entry("ds")
        assert entry is not None
        assert entry.tasks == sorted(entry.tasks)

    def test_version_bump_applied(self, tmp_path: Path) -> None:
        task = tmp_path / "t"
        task.mkdir()
        registry_path = tmp_path / "r.json"
        from contracts.dataset_registry import save_registry

        r1 = add_dataset_entry(registry_path, str(task), "ds", "1.0")
        save_registry(r1, registry_path)
        r2 = add_dataset_entry(
            registry_path, str(task / "other"), "ds", "1.0", bump="minor", check_task_path=False
        )
        entry = r2.get_entry("ds")
        assert entry is not None
        assert entry.version == "1.1"

    def test_dup_task_raises(self, tmp_path: Path) -> None:
        task = tmp_path / "t"
        task.mkdir()
        registry_path = tmp_path / "r.json"
        from contracts.dataset_registry import save_registry

        r1 = add_dataset_entry(registry_path, str(task), "ds", "1.0")
        save_registry(r1, registry_path)
        with pytest.raises(ValueError, match="already in dataset"):
            add_dataset_entry(registry_path, str(task), "ds", "1.0")


# ── Harbor smoke (C7.W3.T4) ──────────────────────────────────────────────────


class TestSmokeDryRun:
    def test_dry_run_builds_argv_no_exec(self) -> None:
        entry = DatasetRegistryEntry(name="my-ds", version="1.0", tasks=[])
        result = smoke_dataset_registry(entry, dry_run=True)
        assert result["passed"]
        assert "harbor" in result["argv"]
        assert "my-ds@1.0" in result["argv"]
        assert result["rc"] == -1  # sentinel: not executed


# ── CLI integration ───────────────────────────────────────────────────────────


class TestDatasetAddCLI:
    def test_help_exits_zero(self) -> None:
        r = _run(["--help"])
        assert r.returncode == 0

    def test_missing_required_args_fails(self) -> None:
        r = _run(["--registry", "x.json"])
        assert r.returncode != 0

    def test_creates_registry_file(self, tmp_path: Path) -> None:
        task = tmp_path / "t"
        task.mkdir()
        reg = tmp_path / "r.json"
        r = _run(
            ["--registry", str(reg), "--task", str(task), "--dataset", "ds", "--version", "1.0"]
        )
        assert r.returncode == 0
        assert reg.exists()
        registry = load_registry(reg)
        assert registry.get_entry("ds") is not None

    def test_deterministic_output_same_input(self, tmp_path: Path) -> None:
        """Same input twice → byte-identical registry JSON (idempotent seed)."""
        task = tmp_path / "t"
        task.mkdir()
        reg = tmp_path / "r.json"
        r1 = _run(["--registry", str(reg), "--task", str(task), "--dataset", "ds"])
        assert r1.returncode == 0
        content1 = reg.read_text()
        # Remove and re-create (simulating re-run from scratch)
        reg.unlink()
        r2 = _run(["--registry", str(reg), "--task", str(task), "--dataset", "ds"])
        assert r2.returncode == 0
        content2 = reg.read_text()
        assert content1 == content2

    def test_missing_task_path_fails(self, tmp_path: Path) -> None:
        reg = tmp_path / "r.json"
        r = _run(["--registry", str(reg), "--task", str(tmp_path / "nope"), "--dataset", "ds"])
        assert r.returncode == 1
        assert "ERROR" in r.stderr

    def test_bump_minor_updates_version(self, tmp_path: Path) -> None:
        task = tmp_path / "t"
        task.mkdir()
        reg = tmp_path / "r.json"
        _run(["--registry", str(reg), "--task", str(task), "--dataset", "ds", "--version", "1.0"])
        task2 = tmp_path / "t2"
        task2.mkdir()
        r = _run(
            ["--registry", str(reg), "--task", str(task2), "--dataset", "ds", "--bump", "minor"]
        )
        assert r.returncode == 0
        registry = load_registry(reg)
        entry = registry.get_entry("ds")
        assert entry is not None
        assert entry.version == "1.1"

    def test_dry_run_does_not_write_registry(self, tmp_path: Path) -> None:
        task = tmp_path / "t"
        task.mkdir()
        reg = tmp_path / "r.json"
        r = _run(
            [
                "--registry",
                str(reg),
                "--task",
                str(task),
                "--dataset",
                "ds",
                "--dry-run",
            ]
        )
        assert r.returncode == 0
        assert not reg.exists()
        assert "DRY-RUN" in r.stdout

    def test_invalid_metadata_fails_closed(self, tmp_path: Path) -> None:
        task = tmp_path / "t"
        task.mkdir()
        (task / "metadata.json").write_text("{bad json")
        reg = tmp_path / "r.json"
        r = _run(
            [
                "--registry",
                str(reg),
                "--task",
                str(task),
                "--dataset",
                "ds",
            ]
        )
        assert r.returncode == 1
        assert "ERROR" in r.stderr


# ── Registry model contract tests (C7.W3.T1) ─────────────────────────────────


class TestDatasetRegistryModel:
    def test_empty_registry_valid(self) -> None:
        r = DatasetRegistry()
        assert r.entries == []

    def test_dup_entry_name_raises(self) -> None:
        with pytest.raises(Exception, match="duplicate"):
            DatasetRegistry(
                entries=[
                    DatasetRegistryEntry(name="ds", version="1.0"),
                    DatasetRegistryEntry(name="ds", version="2.0"),
                ]
            )

    def test_dup_task_in_entry_raises(self) -> None:
        with pytest.raises(Exception, match="duplicate task"):
            DatasetRegistryEntry(name="ds", version="1.0", tasks=["tasks/foo", "tasks/foo"])

    def test_entry_ref_format(self) -> None:
        e = DatasetRegistryEntry(name="my-ds", version="1.2")
        assert e.ref == "my-ds@1.2"

    def test_load_legacy_single_entry_form(self, tmp_path: Path) -> None:
        """load_registry accepts legacy {name, version, tasks, metrics} dict form."""
        from contracts.dataset_registry import load_registry

        p = tmp_path / "r.json"
        p.write_text(json.dumps({"name": "ds", "version": "1.0", "tasks": [], "metrics": []}))
        registry = load_registry(p)
        assert registry.get_entry("ds") is not None

    def test_schema_snapshot_exists(self) -> None:
        schema_path = Path(__file__).parent.parent.parent / "schemas" / "DatasetRegistry.json"
        assert schema_path.exists(), "Missing DatasetRegistry.json schema — run `make gen`"
