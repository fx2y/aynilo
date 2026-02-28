"""Judge adapter ABI: Protocol seam for vendor-specific LLM judge backends.

Mirror of runtime/abi.py SandboxProvider pattern: Protocol + factory.
Vendors implement JudgeAdapter; harness code imports only this module.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from contracts.judge import LLMJudgeConfig


@runtime_checkable
class JudgeAdapter(Protocol):
    """Single structured evaluate call; keep vendors out of harness code."""

    name: str

    async def evaluate(self, prompt: str, *, cfg: LLMJudgeConfig) -> str:
        """Call judge LLM with prompt + config; return raw string response."""
        ...


class StubJudgeAdapter:
    """Deterministic stub: returns cfg-pinned JSON for unit tests; no network."""

    name = "stub"

    def __init__(
        self, response: str = '{"score":1.0,"rationale_short":"ok","evidence":[],"tags":[]}'
    ) -> None:
        self._response = response

    async def evaluate(self, prompt: str, *, cfg: LLMJudgeConfig) -> str:
        return self._response


_REGISTRY: dict[str, Any] = {"stub": StubJudgeAdapter}


def get_judge_adapter(name: str, **kwargs: Any) -> JudgeAdapter:
    """Factory: instantiate a registered JudgeAdapter by name."""
    cls = _REGISTRY.get(name)
    if cls is None:
        raise KeyError(f"No judge adapter registered for {name!r}. Available: {list(_REGISTRY)}")
    adapter: JudgeAdapter = cls(**kwargs)
    return adapter


def register_judge_adapter(name: str, cls: type[JudgeAdapter]) -> None:
    """Register a JudgeAdapter implementation (called by vendor modules)."""
    _REGISTRY[name] = cls
