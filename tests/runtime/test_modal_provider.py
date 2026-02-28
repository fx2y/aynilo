"""Modal provider unit tests.

Live tests require Modal credentials and are skipped otherwise.
Pure unit tests validate the adapter shape without hitting Modal API.
"""

from __future__ import annotations

from pathlib import Path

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

        sbx = ModalSandbox(_StubSbx())
        assert sbx.object_id is None


class TestModalExecConfig:
    """Validate ModalSandbox.exec uses the native SDK env/workdir hooks."""

    @pytest.mark.anyio
    async def test_exec_uses_native_env_and_workdir(self) -> None:
        from runtime.providers.common import DEFAULT_WORKDIR
        from runtime.providers.modal_provider import ModalProcess, ModalSandbox

        captured: list[tuple[tuple[object, ...], dict[str, object]]] = []

        class _FakeProc:
            stdout: object = None
            stderr: object = None

            async def wait(self) -> int:
                return 0

        class _FakeSbx:
            object_id = "fake-id"

            class _exec:
                @staticmethod
                async def aio(*args: object, **kwargs: object) -> _FakeProc:
                    captured.append((args, kwargs))
                    return _FakeProc()

            exec = _exec()

        sbx = ModalSandbox(_FakeSbx())
        env = {"RUN_ID": "r1", "SEED": "0"}
        proc = await sbx.exec(["echo", "hello"], timeout_s=10, env=env)

        assert isinstance(proc, ModalProcess)
        assert len(captured) == 1
        args, kwargs = captured[0]
        assert args == ("echo", "hello")
        assert kwargs.get("timeout") == 10
        assert kwargs.get("workdir") == DEFAULT_WORKDIR
        assert kwargs.get("env") == {"RUN_ID": "r1", "SEED": "0"}

    @pytest.mark.anyio
    async def test_exec_omits_env_when_empty(self) -> None:
        from runtime.providers.common import DEFAULT_WORKDIR
        from runtime.providers.modal_provider import ModalSandbox

        captured: list[tuple[tuple[object, ...], dict[str, object]]] = []

        class _FakeProc:
            stdout: object = None
            stderr: object = None

        class _FakeSbx:
            object_id = "fake-id"

            class _exec:
                @staticmethod
                async def aio(*args: object, **kwargs: object) -> _FakeProc:
                    captured.append((args, kwargs))
                    return _FakeProc()

            exec = _exec()

        sbx = ModalSandbox(_FakeSbx())
        await sbx.exec(["echo", "hi"], timeout_s=5, env={})

        args, kwargs = captured[0]
        assert args == ("echo", "hi")
        assert kwargs.get("workdir") == DEFAULT_WORKDIR
        assert kwargs.get("env") is None

    @pytest.mark.anyio
    async def test_copy_out_reads_remote_file(self, tmp_path: Path) -> None:
        from runtime.providers.modal_provider import ModalSandbox

        class _AsyncMethod:
            def __init__(self, fn: object) -> None:
                self.aio = fn

        class _FakeRemote:
            def __init__(self) -> None:
                self._chunks = [b"abc", b"123", b""]
                self.read = _AsyncMethod(self._read)
                self.close = _AsyncMethod(self._close)

            async def _read(self, n: int) -> bytes:
                return self._chunks.pop(0)

            async def _close(self) -> None:
                pass

        class _FakeSbx:
            object_id = "fake-id"

            def __init__(self) -> None:
                self._remote = _FakeRemote()
                self.open = _AsyncMethod(self._open)

            async def _open(self, path: str, mode: str) -> _FakeRemote:
                assert path == "/work/out.txt"
                assert mode == "rb"
                return self._remote

        sbx = ModalSandbox(_FakeSbx())
        target = tmp_path / "copied.bin"
        await sbx.copy_out("/work/out.txt", str(target))

        assert target.read_bytes() == b"abc123"


class TestModalCredDetection:
    def test_requires_full_env_pair(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        from tests.runtime.conftest import _modal_creds_available

        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setenv("MODAL_TOKEN_ID", "tid")
        monkeypatch.delenv("MODAL_TOKEN_SECRET", raising=False)

        assert _modal_creds_available() is False

    def test_accepts_active_profile(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        from tests.runtime.conftest import _modal_creds_available

        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.delenv("MODAL_TOKEN_ID", raising=False)
        monkeypatch.delenv("MODAL_TOKEN_SECRET", raising=False)
        (tmp_path / ".modal.toml").write_text(
            "[default]\nactive = true\ntoken_id = 'tid'\ntoken_secret = 'tsecret'\n",
            encoding="utf-8",
        )

        assert _modal_creds_available() is True

    def test_skip_reason_names_missing_package(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from tests.runtime import conftest

        monkeypatch.setattr(conftest, "_modal_package_available", lambda: False)
        monkeypatch.setattr(conftest, "_modal_creds_available", lambda: True)

        assert (
            conftest._modal_skip_reason() == "Modal package not installed; run `uv sync --locked`"
        )

    def test_skip_reason_names_missing_creds(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from tests.runtime import conftest

        monkeypatch.setattr(conftest, "_modal_package_available", lambda: True)
        monkeypatch.setattr(conftest, "_modal_creds_available", lambda: False)

        assert conftest._modal_skip_reason() == "Modal credentials not available"


@pytest.mark.live
@pytest.mark.modal
@pytest.mark.anyio
async def test_modal_create_exec_echo(skip_no_modal: None, require_asyncio: None) -> None:
    """Live: create Modal sandbox, exec from /work, stream stdout, wait, terminate."""
    from contracts.task import TaskSpec
    from runtime.providers.modal_provider import ModalProvider

    provider = ModalProvider()
    task = TaskSpec(
        name="modal-echo",
        version="0.1.0",
        image="docker.io/library/busybox@sha256:b3255e7dfbcd10cb367af0d409747d511aeb66dfac98cf30e97e87e4207dd76f",
        cmd=["echo", "hello"],
        timeout_s=60,
    )

    sbx = await provider.create(task)
    proc = await sbx.exec(
        ["sh", "-lc", "pwd && printf hello > out.txt && cat out.txt"],
        timeout_s=10,
        env={},
    )
    out: list[bytes] = []
    async for chunk in proc.stdout:
        out.append(chunk)
    code = await proc.wait()
    await sbx.terminate()

    stdout = b"".join(out)
    assert code == 0
    assert b"/work" in stdout
    assert b"hello" in stdout
