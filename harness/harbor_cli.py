"""Harbor/TB CLI shim: thin subprocess boundary; never reimplements Harbor semantics."""

from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence


def harbor_exec(
    argv: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
    cwd: str | None = None,
) -> tuple[int, str, str]:
    """Shell to `harbor`; return (returncode, stdout, stderr)."""
    proc = subprocess.run(list(argv), text=True, capture_output=True, check=False, env=env, cwd=cwd)
    return proc.returncode, proc.stdout, proc.stderr


def tb_exec(
    argv: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
    cwd: str | None = None,
) -> tuple[int, str, str]:
    """Shell to `tb`; return (returncode, stdout, stderr)."""
    proc = subprocess.run(list(argv), text=True, capture_output=True, check=False, env=env, cwd=cwd)
    return proc.returncode, proc.stdout, proc.stderr


class HarborRunner:
    """Builds argv for Harbor/TB; caller can inspect and replay the exact command."""

    def build_harbor_argv(
        self,
        dataset_ref: str,
        *,
        agent: str,
        model: str,
        seed: int = 0,  # stored in run meta; harbor 0.1.45 has no --seed flag
        max_tasks: int = 0,
        concurrency: int = 1,
        extra: Sequence[str] = (),
    ) -> list[str]:
        argv = [
            "harbor",
            "run",
            "-d",
            dataset_ref,
            "--agent",
            agent,
            "--model",
            model,
            "--n-concurrent",
            str(concurrency),
        ]
        if max_tasks > 0:
            argv += ["--n-tasks", str(max_tasks)]
        argv += list(extra)
        return argv

    def build_tb_argv(
        self,
        dataset_path: str,
        *,
        agent: str,
        model: str | None = None,
        extra: Sequence[str] = (),
    ) -> list[str]:
        argv = ["tb", "run", "--dataset-path", dataset_path, "--agent", agent]
        if model:
            argv += ["--model", model]
        argv += list(extra)
        return argv

    def run_harbor(
        self,
        dataset_ref: str,
        *,
        agent: str,
        model: str,
        seed: int = 0,
        max_tasks: int = 0,
        concurrency: int = 1,
        extra: Sequence[str] = (),
        env: Mapping[str, str] | None = None,
        cwd: str | None = None,
    ) -> tuple[list[str], tuple[int, str, str]]:
        """Build argv + execute; return (argv, (rc, stdout, stderr)) for logging."""
        argv = self.build_harbor_argv(
            dataset_ref,
            agent=agent,
            model=model,
            seed=seed,
            max_tasks=max_tasks,
            concurrency=concurrency,
            extra=extra,
        )
        return argv, harbor_exec(argv, env=env, cwd=cwd)

    def run_tb(
        self,
        dataset_path: str,
        *,
        agent: str,
        model: str | None = None,
        extra: Sequence[str] = (),
        env: Mapping[str, str] | None = None,
        cwd: str | None = None,
    ) -> tuple[list[str], tuple[int, str, str]]:
        """Build argv + execute tb; return (argv, (rc, stdout, stderr)) for logging."""
        argv = self.build_tb_argv(dataset_path, agent=agent, model=model, extra=extra)
        return argv, tb_exec(argv, env=env, cwd=cwd)
