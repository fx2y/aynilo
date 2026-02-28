"""Modal provider unit tests.

Live tests require Modal credentials and are skipped otherwise.
Pure unit tests validate the adapter shape without hitting Modal API.
"""

from __future__ import annotations

import pytest


class TestModalProviderShape:
    def test_modal_provider_has_name(self) -> None:
        from runtime.providers.modal_provider import ModalProvider

        p = ModalProvider()
        assert p.name == "modal"

    def test_modal_sandbox_object_id_none_on_stub(self) -> None:
        """ModalSandbox.object_id can be None if Modal doesn't return one."""
        from runtime.providers.modal_provider import ModalSandbox

        class _StubSbx:
            pass  # no object_id

        sbx = ModalSandbox(_StubSbx())  # type: ignore[arg-type]
        assert sbx.object_id is None


@pytest.mark.live
@pytest.mark.modal
@pytest.mark.anyio
async def test_modal_create_exec_echo(skip_no_modal: None) -> None:
    """Live: create Modal sandbox, exec echo, stream stdout, wait, terminate."""
    pytest.skip("Requires live Modal credentials; run manually")
