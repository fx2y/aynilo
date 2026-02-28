"""Async byte-stream utilities shared across local provider and future adapters."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator


async def read_asyncio_stream(stream: asyncio.StreamReader | None) -> AsyncIterator[bytes]:
    """Yield 4 KiB chunks from asyncio.StreamReader; handle None stream gracefully."""
    if stream is None:
        return
    while True:
        chunk = await stream.read(4096)
        if not chunk:
            break
        yield chunk
