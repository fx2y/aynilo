"""Provider factory: RunSpec provider selection -> SandboxProvider instance.

Callers never import Modal/local providers directly; use get_provider().
"""

from __future__ import annotations

from runtime.abi import SandboxProvider


def get_provider(provider_name: str) -> SandboxProvider:
    """Return provider instance for name; fail fast on unknown/unavailable."""
    if provider_name == "modal":
        from runtime.providers.modal_provider import ModalProvider

        return ModalProvider()
    if provider_name == "local":
        from runtime.providers.local_provider import LocalProvider

        return LocalProvider()
    raise ValueError(f"Unknown provider: {provider_name!r}. Valid: 'local', 'modal'")
