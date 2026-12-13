"""Exercise the OctoPrint file and lifecycle boundary."""

from __future__ import annotations

import asyncio
import base64
from io import BytesIO
from json import loads
from typing import TYPE_CHECKING
from unittest.mock import Mock

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from PIL import Image
from print_preview import listener
from print_preview.listener import Listener
from print_preview.protocol import IMAGE_TOPIC
from yarl import URL

if TYPE_CHECKING:
    from pathlib import Path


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
    monkeypatch.setattr(listener, "SPOOL_DIRECTORY", tmp_path)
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
            "progress": {"completion": 33.46, "printTime": 9808, "printTimeLeft": 2352},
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
                assert loads(broker.publish.call_args.args[1])[
                    "completion"
                ] == pytest.approx(80.6579, abs=0.0001)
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
    broker = Mock()
    service = Listener(URL("http://octopi.local/"), Mock(), broker)
    source = BytesIO()
    Image.new("RGB", (20, 10), "blue").save(source, format="PNG")
    header = bytearray()
    service.embedded_thumbnail(
        header,
        b"; thumbnail begin 20x10 128\n; "
        + base64.b64encode(source.getvalue())
        + b"\n; thumbnail ",
        tmp_path,
    )
    service.embedded_thumbnail(header, b"end\n", tmp_path)

    images = [
        call for call in broker.publish.call_args_list if call.args[0] == IMAGE_TOPIC
    ]
    (published,) = images
    assert published.kwargs == {"qos": 1, "retain": True}
    with Image.open(BytesIO(published.args[1])) as retained:
        assert retained.format == "GIF"
        assert retained.convert("RGB").getpixel((32, 32)) == (0, 0, 255)

    asyncio.run(service.clear())
    blank = broker.publish.call_args_list[-2]
    assert blank.args[0] == IMAGE_TOPIC
    with Image.open(BytesIO(blank.args[1])) as retained:
        assert retained.size == (64, 64)
        assert retained.convert("RGB").getbbox() is None

    with Image.open(tmp_path / "thumbnail.png") as image:
        assert image.size == (64, 64)
        assert image.convert("RGB").getpixel((32, 32)) == (0, 0, 255)


def test_failed_download_and_immediate_reprint_own_separate_spools(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed download releases its spool before another print can acquire one.

    Args:
        tmp_path: Isolated spool and published-asset directories.
        monkeypatch: Scoped replacement for the service spool.
    """
    cache = tmp_path / "cache"
    cache.mkdir()
    directory = tmp_path / "assets"
    directory.mkdir()
    monkeypatch.setattr(listener, "SPOOL_DIRECTORY", cache)

    async def exercise() -> None:
        """Hold the HTTP download open until the listener cancels its worker."""
        attempts: list[Path] = []
        downloading = asyncio.Event()
        release = asyncio.Event()

        async def record(_request: web.Request) -> web.Response:  # ruff: ignore[unused-async] — aiohttp route handler.
            """Return OctoPrint's reference for the selected file.

            Args:
                _request: Incoming file metadata request.

            Returns:
                File record with a relative G-code URL.
            """
            return web.json_response({"refs": {"download": "/job.gcode"}})

        async def download(request: web.Request) -> web.StreamResponse:
            """Hold a partial response until the print is cancelled.

            Args:
                request: Incoming file download request.

            Returns:
                The partial G-code response.
            """
            (spool,) = cache.glob("*.gcode")
            attempts.append(spool)
            if len(attempts) == 1:
                raise web.HTTPServiceUnavailable

            response = web.StreamResponse()
            await response.prepare(request)
            await response.write(b"G1 X10 E1\n" * 8192)
            await release.wait()
            return response

        app = web.Application()
        app.router.add_get("/api/files/local/job.gcode", record)
        app.router.add_get("/job.gcode", download)
        async with (
            TestServer(app) as server,
            aiohttp.ClientSession(raise_for_status=True) as http,
        ):
            service = Listener(server.make_url("/"), http, Mock())
            monkeypatch.setattr(
                service,
                "embedded_thumbnail",
                Mock(side_effect=lambda *_: downloading.set()),
            )
            file = listener.JobFile(origin="local", path="job.gcode")
            service.worker = asyncio.create_task(service.produce(file, directory))
            failed = service.worker
            await failed
            assert service.worker is None
            assert not attempts[0].exists()

            service.worker = asyncio.create_task(service.produce(file, directory))
            try:
                await asyncio.wait_for(downloading.wait(), timeout=5)
                (spool,) = cache.glob("*.gcode")
                assert spool == attempts[1] != attempts[0]
                assert spool.stat().st_size > 0

                await service.clear()
                assert not spool.exists()
            finally:
                release.set()
                await service.clear()

    asyncio.run(exercise())
