"""load_environment: single public entrypoint; composes protocol-backed builders.

C4.K2: expose ONLY load_environment; internals stay private via _builders.
No side-effectful global state; args hash proves determinism.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from envs.abi import (
    DatasetSource,
    RolloutSink,
    ToolExecutor,
    get_dataset_source,
    get_rollout_sink,
    get_tool_executor,
)


class Environment:
    """Composed env: dataset_source + tool_executor + rollout_sink + args digest.

    args_hash: sha256[:16] of canonical JSON of all args — determinism proof.
    This is the ONLY public surface for env composition (C4.K2).
    """

    def __init__(
        self,
        dataset_source: DatasetSource,
        tool_executor: ToolExecutor,
        rollout_sink: RolloutSink,
        args_hash: str,
    ) -> None:
        self.dataset_source = dataset_source
        self.tool_executor = tool_executor
        self.rollout_sink = rollout_sink
        self.args_hash = args_hash


def _args_digest(args: dict[str, Any]) -> str:
    """sha256[:16] of canonical JSON — stable across Python restarts."""
    canon = json.dumps(args, sort_keys=True, default=str)
    return hashlib.sha256(canon.encode()).hexdigest()[:16]


def _partition_prefixed_kwargs(
    kwargs: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Split kwargs by ds_/te_/rs_ prefixes; reject unknown keys."""
    unknown = sorted(k for k in kwargs if not k.startswith(("ds_", "te_", "rs_")))
    if unknown:
        keys = ", ".join(unknown)
        raise ValueError(f"Unknown load_environment kwargs (expected ds_/te_/rs_ prefix): {keys}")
    ds_kw = {k[3:]: v for k, v in kwargs.items() if k.startswith("ds_")}
    te_kw = {k[3:]: v for k, v in kwargs.items() if k.startswith("te_")}
    rs_kw = {k[3:]: v for k, v in kwargs.items() if k.startswith("rs_")}
    return ds_kw, te_kw, rs_kw


def load_environment(
    *,
    dataset_source: str,
    tool_executor: str,
    rollout_sink: str,
    **kwargs: Any,
) -> Environment:
    """Thin composition root: resolve named factories + return deterministic Environment.

    All configuration is captured in kwargs; args_hash proves identical inputs -> identical env.
    Registered factories are resolved from envs.abi registries; no global side effects.
    """
    args: dict[str, Any] = {
        "dataset_source": dataset_source,
        "tool_executor": tool_executor,
        "rollout_sink": rollout_sink,
        **kwargs,
    }
    ds_kw, te_kw, rs_kw = _partition_prefixed_kwargs(kwargs)
    ds: DatasetSource = get_dataset_source(dataset_source, **ds_kw)
    te: ToolExecutor = get_tool_executor(tool_executor, **te_kw)
    rs: RolloutSink = get_rollout_sink(rollout_sink, **rs_kw)
    return Environment(
        dataset_source=ds,
        tool_executor=te,
        rollout_sink=rs,
        args_hash=_args_digest(args),
    )
