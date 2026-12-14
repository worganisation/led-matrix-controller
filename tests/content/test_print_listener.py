"""Exercise the OctoPrint file and lifecycle boundary."""

from __future__ import annotations

import asyncio
import base64
from io import BytesIO
from json import loads
from time import time
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, Mock

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from PIL import Image
from print_preview import listener
from print_preview.listener import Event, JobFile, Listener
from print_preview.protocol import IMAGE_TOPIC
from print_preview.render import camera, motion, read_print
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
    file = JobFile(origin="local", path=filename, size=1000, date=1234)
    printer_state = "Printing"
    progress = {
        "completion": 33.46,
        "filepos": 333,
        "printTime": 9808,
        "printTimeLeft": 2352,
    }

    async def job(_request: web.Request) -> web.Response:  # ruff: ignore[unused-async] — aiohttp route handler.
        """Expose the current file even after OctoPrint goes idle.

        Args:
            _request: Incoming request.

        Returns:
            Current printer and selected-file metadata.
        """
        return web.json_response({
            "state": printer_state,
            "progress": progress,
            "job": {"file": file.model_dump()},
        })

    async def record(request: web.Request) -> web.Response:  # ruff: ignore[unused-async] — aiohttp route handler.
        """Provide a thumbnail-only record scoped to the requested storage path.

        Args:
            request: OctoPrint HTTP request.

        Returns:
            The file-specific thumbnail reference.
        """
        assert request.match_info["file"] == filename
        return web.json_response({
            **file.model_dump(),
            "refs": {},
            "thumbnail": "thumbnail.png",
        })

    async def thumbnail(_request: web.Request) -> web.Response:  # ruff: ignore[unused-async] — aiohttp route handler.
        """Return the slicer image associated with this file.

        Args:
            _request: Incoming request.

        Returns:
            PNG response for the job.
        """
        return web.Response(body=source.getvalue(), content_type="image/png")

    async def exercise() -> None:
        """Drive an idle transition and reprint through the actual HTTP client."""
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


def test_pause_resume_and_file_position_reset(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reuse assets across pauses and detect a restart even if the start event was lost.

    Args:
        tmp_path: Private runtime directory.
        monkeypatch: Isolate the worker and run directory.
    """
    monkeypatch.setattr(listener, "DIRECTORY", tmp_path)
    service = Listener(URL("http://octopi.local/"), Mock(), Mock())
    produce = AsyncMock()
    monkeypatch.setattr(service, "produce", produce)
    file = JobFile(origin="local", path="part.gcode", size=1000, date=1234)

    async def exercise() -> None:
        """Feed consecutive active observations into the same listener."""
        try:
            await service.update(file, {"filepos": 333}, paused=False)
            assert service.worker is not None
            await service.worker
            run = service.run_id

            await service.update(file, {"filepos": 340}, paused=True)
            await service.update(file, {"filepos": 450}, paused=True)
            assert service.paused
            assert service.position == 340

            await service.update(file, {"filepos": 451}, paused=False)
            assert service.position == 451
            assert service.run_id == run
            produce.assert_awaited_once()

            await service.update(file, {"filepos": 0}, paused=False)
            assert service.run_id != run
            assert service.worker is not None
            await service.worker
            assert produce.await_count == 2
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
            return web.json_response({
                **file.model_dump(),
                "refs": {"download": "/downloads/files/local/job.gcode"},
            })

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
        app.router.add_get("/downloads/files/local/job.gcode", download)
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
            file = JobFile(origin="local", path="job.gcode", size=100000, date=1234)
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


@pytest.mark.parametrize(
    ("terminal", "expected"),
    [
        ({"name": "PrintDone"}, "finished"),
        ({"name": "PrintFailed"}, "idle"),
        ({"name": "PrintCancelled"}, "idle"),
        ({"name": "PrintDone", "origin": None}, "idle"),
        ({"name": "PrintDone", "path": None}, "idle"),
        ({"name": "PrintDone", "path": "other.gcode"}, "idle"),
        ({"name": "PrintDone", "duration": 30}, "idle"),
        ({"name": "PrintDone", "size": 401}, "idle"),
        ({"name": "PrintDone", "timestamp": 1}, "idle"),
    ],
)
def test_completion_requires_the_same_run(
    terminal: dict[str, object],
    expected: str,
) -> None:
    """Distinguish an exact, current success from an ambiguous or delayed event.

    Args:
        terminal: Completion event fields to override.
        expected: Expected terminal lease.
    """
    file = JobFile(origin="local", path="part.gcode", size=400, date=1234)
    broker = Mock()
    service = Listener(URL("http://octopi.local/"), Mock(), broker)
    service.file = file
    service.run_id = "a" * 32 + "-job"
    service.phase = "ready"
    service.started = time() - 50
    service.confirmed = time()
    service.elapsed = 49
    event = Event.model_validate({
        "timestamp": time(),
        "origin": file.origin,
        "path": file.path,
        "size": file.size,
        "duration": 50,
        **terminal,
    })
    progress = {"filepos": 400, "printTime": 50}

    asyncio.run(service.finish(file, progress, event))
    state = loads(broker.publish.call_args.args[1])
    assert state["phase"] == expected
    if expected == "finished":
        assert state["run"] == "a" * 32 + "-job"
        assert state["position"] == state["size"] == 400
        assert time() < state["expires"] <= time() + listener.FINISH_SECONDS
    else:
        assert not state["run"]


def ready_job() -> tuple[Listener, Event, dict[str, object]]:
    """Provide a verified run, its success event and a mutable OctoPrint response.

    Returns:
        Listener, matching event and the next job API payload.
    """
    file = JobFile(origin="local", path="part.gcode", size=400, date=1234)
    job: dict[str, object] = {
        "state": "Printing",
        "job": {"file": file.model_dump()},
        "progress": {"filepos": 395, "printTime": 49},
    }
    http = MagicMock()
    http.get.return_value.__aenter__.return_value.json = AsyncMock(return_value=job)
    service = Listener(URL("http://octopi.local/"), http, Mock())
    service.file = file
    service.run_id = "a" * 32 + "-job"
    service.phase = "ready"
    service.started = time() - 50
    service.confirmed = time()
    service.elapsed = 49
    service.position = 390
    event = Event(
        name="PrintDone",
        timestamp=time(),
        origin=file.origin,
        path=file.path,
        size=file.size,
        duration=50.2,
    )
    return service, event, job


@pytest.mark.parametrize("first", ["Printing", "Finishing", "Operational"])
@pytest.mark.parametrize(("offset", "elapsed"), [(395, 50), (400, 49)])
def test_event_precedes_final_counters(first: str, offset: int, elapsed: int) -> None:
    """Wait for both final counters regardless of the state when PrintDone arrives.

    Args:
        first: State returned by the poll triggered by the event.
        offset: Byte count during the intermediate poll.
        elapsed: Job duration reported during that poll.
    """
    service, done, job = ready_job()
    run = service.run_id

    async def exercise() -> None:
        """Advance one counter at a time and confirm only the original run."""
        job["state"] = first
        await service.reconcile(fresh=False, done=done)
        assert (service.phase, service.run_id) == ("ready", run)

        job.update(state="Finishing", progress={"filepos": offset, "printTime": elapsed})
        await service.reconcile(fresh=False)
        assert (service.phase, service.run_id) == ("ready", run)

        job.update(state="Operational", progress={"filepos": 400, "printTime": 50})
        await service.reconcile(fresh=False)
        assert service.run_id == run
        assert service.phase == "finished"

    asyncio.run(exercise())


def test_final_poll_precedes_event() -> None:
    """Hold a final API observation until the matching event arrives."""
    service, done, job = ready_job()
    job.update(state="Operational", progress={"filepos": 400, "printTime": 50})
    asyncio.run(service.reconcile(fresh=False))
    assert (service.phase, service.finish_until) == ("ready", 0)

    asyncio.run(service.reconcile(fresh=False, done=done))
    assert service.phase == "finished"


def test_pending_success_expires(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a matching final report outside the completion event's freshness window.

    Args:
        monkeypatch: Control the listener's observation time.
    """
    service, done, job = ready_job()
    asyncio.run(service.reconcile(fresh=False, done=done))
    monkeypatch.setattr(
        listener,
        "time",
        lambda: done.timestamp + listener.CONFIRM_SECONDS + 1,
    )
    job.update(state="Operational", progress={"filepos": 400, "printTime": 50})
    asyncio.run(service.reconcile(fresh=False))
    assert service.phase == "idle"
    assert not service.run_id


@pytest.mark.parametrize(
    "boundary",
    [
        "start",
        "reset",
        "replaced",
        "PrintCancelled",
        "PrintFailed",
        "Disconnected",
        "offline",
    ],
)
def test_reprint_cannot_inherit_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    boundary: str,
) -> None:
    """Verify that the same file needs its own completion after a run boundary.

    Args:
        tmp_path: Isolated asset directory for the replacement job.
        monkeypatch: Replace asset downloads with an isolated worker.
        boundary: Cause of the switch to a new run.
    """
    service, done, job = ready_job()
    monkeypatch.setattr(listener, "DIRECTORY", tmp_path)
    monkeypatch.setattr(service, "produce", AsyncMock())
    monkeypatch.setattr(listener, "time", lambda: done.timestamp)
    old_run = service.run_id

    async def exercise() -> None:
        """Replace the run and offer identical final counters without a new event."""
        await service.reconcile(fresh=False, done=done)
        if boundary in {"PrintCancelled", "PrintFailed", "Disconnected"}:
            events = AsyncMock(spec=asyncio.Queue)
            events.get.side_effect = [
                done.model_copy(update={"name": boundary}),
                asyncio.CancelledError,
            ]
            with pytest.raises(asyncio.CancelledError):
                await listener.watch(service, events)
        elif boundary == "offline":
            job["state"] = "Offline"
            await service.reconcile(fresh=False)
        elif boundary == "replaced":
            assert service.file is not None
            job["job"] = {"file": {**service.file.model_dump(), "date": 1235}}
        elif boundary == "reset":
            job["progress"] = {"filepos": 0, "printTime": 0}

        job["state"] = "Printing"
        await service.reconcile(fresh=boundary == "start")
        assert service.run_id
        assert service.run_id != old_run
        assert service.worker is not None
        await service.worker
        service.phase = "ready"

        job.update(state="Operational", progress={"filepos": 400, "printTime": 50})
        await service.reconcile(fresh=False)
        assert service.phase == "ready"
        await service.clear()

    asyncio.run(exercise())


def test_byte_offsets_follow_model_extrusions(tmp_path: Path) -> None:
    """Index original bytes and include travel time without depositing extra material.

    Args:
        tmp_path: Private directory for a short synthetic toolpath.
    """
    path = tmp_path / "part.gcode"
    first = (
        "; café\r\nM83\r\n;TYPE:Skirt/Brim\r\nG1 X20 E1 F600\r\nG1 Z0.2\r\n"
        ";TYPE:External perimeter\r\nG1 X30 E1\r\n"
    ).encode()
    second = b"G1 X40 E-1\nG1 F1800\nG1 Y30\n;TYPE:Internal infill\nG1 X20 E1 F600\n"
    path.write_bytes(first + second + b"G1 X90\n")
    roads, offsets, times = read_print(path)

    assert offsets.tolist() == [len(first), len(first + second)]
    assert roads[:, (0, 1, 3, 4)].tolist() == [[20, 0, 30, 0], [40, 30, 20, 30]]
    assert times[0].tolist() == pytest.approx([2.02, 3.02])
    assert times[1].tolist() == pytest.approx([5.02, 7.02])

    poses = motion(roads, offsets, times, camera(roads))
    assert poses["seconds"].tolist() == pytest.approx([3.02, 5.02, 7.02])
    assert poses["offset"].tolist() == [
        len(first),
        len(first + second) - 1,
        len(first + second),
    ]
