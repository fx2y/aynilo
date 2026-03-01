"""Env package: protocol seams + harborless executor for RL training bridge.

Public surface (C4.K2): load_environment + protocol types only.
All concrete builders are package-private (envs._*).
"""

from envs.abi import DatasetSource, ExampleRecord, RolloutSink, ToolExecutor
from envs.factory import Environment, load_environment

__all__ = [
    "DatasetSource",
    "Environment",
    "ExampleRecord",
    "RolloutSink",
    "ToolExecutor",
    "load_environment",
]
