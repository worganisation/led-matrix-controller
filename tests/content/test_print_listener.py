"""Exercise the OctoPrint file and lifecycle boundary."""

from __future__ import annotations

import asyncio
import base64
from io import BytesIO
from json import loads
from typing import TYPE_CHECKING
from unittest.mock import Mock

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
from PIL import Image
from print_preview import listener
from print_preview.listener import Listener
from yarl import URL

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_same_file_reprint_uses_new_assets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reusing a nested filename creates an independent run and retires its assets.

    Args:
        tmp_path: Isolated runtime directory.
        monkeypatch: Scoped replacements for the content registry and asset directory.
    """
    monkeypatch.setattr(listener, "DIRECTORY", tmp_path)
    source = BytesIO()
    Image.new("RGB", (32, 32), "green").save(source, format="PNG")
    filename = "plates/a #1.gcode"
    printer_state = "Printing"

    async def job(_request: web.Request) -> web.Response:  # ruff: ignore[unused-async] — aiohttp route handler.
        """Expose the current file even after OctoPrint goes idle.

        Args:
            _request: Incoming request.

        Returns:
            Current printer and selected-file metadata.
        """
        return web.json_response({
            "state": printer_state,
            "job": {"file": {"origin": "local", "path": filename}},
        })

    async def record(request: web.Request) -> web.Response:  # ruff: ignore[unused-async] — aiohttp route handler.
        """Provide a thumbnail-only record scoped to the requested storage path.

        Args:
            request: OctoPrint HTTP request.

        Returns:
            The file-specific thumbnail reference.
        """
        assert request.match_info["file"] == filename
        return web.json_response({"refs": {}, "thumbnail": "thumbnail.png"})

    async def thumbnail(_request: web.Request) -> web.Response:  # ruff: ignore[unused-async] — aiohttp route handler.
        """Return the slicer image associated with this file.

        Args:
            _request: Incoming request.

        Returns:
            PNG response for the job.
        """
        return web.Response(body=source.getvalue(), content_type="image/png")

    async def exercise() -> None:
        """Drive a pause, cancel and reprint through the actual HTTP client."""
        nonlocal printer_state
        app = web.Application()
        app.router.add_get("/api/job", job)
        app.router.add_get("/api/files/local/{file:.*}", record)
        app.router.add_get("/thumbnail.png", thumbnail)
        broker = Mock()
        async with (
            TestServer(app) as server,
            aiohttp.ClientSession(raise_for_status=True) as http,
        ):
            service = Listener(server.make_url("/"), http, broker)
            try:
                await service.reconcile(fresh=True)
                assert service.worker is not None
                await service.worker
                first_run = service.run_id
                assert (tmp_path / first_run / "thumbnail.png").is_file()
                assert loads(broker.publish.call_args.args[1])["phase"] == "thumbnail"

                printer_state = "Paused"
                await service.reconcile(fresh=False)
                assert service.run_id == first_run

                printer_state = "Operational"
                await service.reconcile(fresh=False)
                assert loads(broker.publish.call_args.args[1])["phase"] == "idle"
                assert not (tmp_path / first_run).exists()

                printer_state = "Printing"
                await service.reconcile(fresh=True)
                assert service.run_id != first_run
                assert service.worker is not None
                await service.worker
                assert (tmp_path / service.run_id / "thumbnail.png").is_file()
            finally:
                await service.clear()

    asyncio.run(exercise())


def test_streamed_thumbnail_crosses_chunk_boundary(tmp_path: Path) -> None:
    """The embedded frame becomes available before the rest of the download arrives.

    Args:
        tmp_path: Isolated runtime directory.
    """
    service = Listener(URL("http://octopi.local/"), Mock(), Mock())
    source = BytesIO()
    Image.new("RGB", (20, 10), "blue").save(source, format="PNG")
    header = bytearray()
    service.embedded_thumbnail(
        header,
        b"; thumbnail begin 20x10 128\n; "
        + base64.b64encode(source.getvalue())
        + b"\n; thumbnail e",
        tmp_path,
    )
    service.embedded_thumbnail(header, b"nd\n", tmp_path)

    with Image.open(tmp_path / "thumbnail.png") as image:
        assert image.size == (64, 64)
        assert image.convert("RGB").getpixel((32, 32)) == (0, 0, 255)
