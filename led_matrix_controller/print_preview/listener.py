"""Translate OctoPrint lifecycle events into local matrix preview assets."""

from __future__ import annotations

import asyncio
import base64
import logging
import re
import sys
from contextlib import suppress
from io import BytesIO
from json import dumps, loads
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import time
from typing import TYPE_CHECKING, Annotated, Literal
from uuid import uuid4

import aiohttp
import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion
from PIL import Image, ImageOps
from print_preview.protocol import ACTIVE_POLL, DIRECTORY, IMAGE_TOPIC, STATE_TOPIC
from pydantic import BaseModel, Field, HttpUrl, SecretStr, ValidationError
from pydantic_settings import BaseSettings
from yarl import URL

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import IO

    from paho.mqtt.reasoncodes import ReasonCode

LOGGER = logging.getLogger(__name__)
EVENTS = (
    "PrintStarted",
    "PrintDone",
    "PrintCancelled",
    "PrintFailed",
    "PrintPaused",
    "PrintResumed",
    "Disconnected",
)
ACTIVE = {
    "Starting",
    "Printing",
    "Finishing",
    "Pausing",
    "Paused",
    "Resuming",
}
THUMBNAIL = re.compile(
    rb"; thumbnail(?:_PNG|_JPG|_QOI)? begin [^\n]*\n(.*?)\n; thumbnail(?:_PNG|_JPG|_QOI)? end",
    re.DOTALL,
)
SPOOL_DIRECTORY = Path("/var/cache/mtrxpi-print-preview")
FULL_PERCENT = 100
FINISH_SECONDS = 17
CONFIRM_SECONDS = 2 * ACTIVE_POLL
LEASE_SECONDS = 3 * ACTIVE_POLL
CACHE_SECONDS = 90
HEADER_LIMIT = 2 * 1024 * 1024


class Settings(BaseSettings):
    """Credentials for the read-only OctoPrint and MQTT connections."""

    octoprint_url: HttpUrl
    octoprint_api_key: SecretStr
    mqtt_username: str
    mqtt_password: SecretStr
    mqtt_host: str = "homeassistant.local"


class JobFile(BaseModel):
    """Identity of the file within OctoPrint storage."""

    origin: Literal["local"]
    path: Annotated[str, Field(min_length=1)]
    date: Annotated[int, Field(gt=0, strict=True)]
    size: Annotated[int, Field(gt=0, strict=True)]


class FileRecord(BaseModel):
    """File-scoped references supplied by OctoPrint and Slicer Thumbnails."""

    refs: dict[str, str]
    thumbnail: str | None = None


class Event(BaseModel):
    """Event identity used to deduplicate broker delivery."""

    timestamp: Annotated[float, Field(allow_inf_nan=False)]
    name: str
    origin: str | None = None
    path: str | None = None
    size: int | None = None
    duration: Annotated[float | None, Field(ge=0, allow_inf_nan=False)] = None

    def matches(self, file: JobFile) -> bool:
        """Match the full identity supplied by an OctoPrint lifecycle event.

        Args:
            file: Selected job confirmed through the job API.

        Returns:
            Whether the event identifies this exact storage path and byte count.
        """
        return (self.origin, self.path, self.size) == (file.origin, file.path, file.size)

    def ends(self, file: JobFile | None) -> bool:
        """Return whether this terminal event belongs to the confirmed job.

        Args:
            file: Job identity reported by OctoPrint.

        Returns:
            Whether this event terminates that file.
        """
        return (
            self.name in {"PrintDone", "PrintFailed", "PrintCancelled", "Disconnected"}
            and file is not None
            and self.path in {None, file.path}
            and self.origin in {None, file.origin}
        )


def completion_percent(progress: Mapping[str, object]) -> float | None:
    """Estimate completion from elapsed and remaining seconds when available.

    Args:
        progress: OctoPrint job progress fields.

    Returns:
        Time-based percentage, or file completion while an ETA is unavailable.
        Returns None when neither measure is available.
    """
    elapsed = progress.get("printTime")
    remaining = progress.get("printTimeLeft")
    if (
        isinstance(elapsed, int)
        and isinstance(remaining, int)
        and elapsed >= 0
        and remaining >= 0
        and (total := elapsed + remaining) > 0
    ):
        return FULL_PERCENT * elapsed / total

    percent = progress.get("completion")
    return (
        percent
        if isinstance(percent, (int, float)) and 0 <= percent <= FULL_PERCENT
        else None
    )


class Listener:
    """Maintain at most one asset-producing task for the confirmed print."""

    def __init__(
        self,
        base: URL,
        http: aiohttp.ClientSession,
        broker: mqtt.Client,
    ) -> None:
        """Bind the OctoPrint origin, authenticated HTTP session and broker.

        Args:
            base: Private base URL of the OctoPrint instance.
            http: Authenticated HTTP client.
            broker: MQTT client for local preview state.
        """
        self.base = base
        self.http = http
        self.broker = broker
        self.file: JobFile | None = None
        self.run_id = ""
        self.phase: Literal["idle", "thumbnail", "ready", "finished"] = "idle"
        self.position: int | None = None
        self.paused = False
        self.started = 0.0
        self.finish_until = 0.0
        self.pending_done: Event | None = None
        self.blank_image_sent = False
        self.confirmed = 0.0
        self.completion: float | None = None
        self.elapsed: int | None = None
        self.worker: asyncio.Task[None] | None = None
        self.directory: TemporaryDirectory[str] | None = None

    def publish(self) -> None:
        """Publish a lease based on the most recent successful job check."""
        self.broker.publish(
            STATE_TOPIC,
            dumps({
                "run": self.run_id,
                "phase": self.phase,
                "completion": self.completion,
                "position": self.position,
                "size": self.file.size if self.file else None,
                "paused": self.paused,
                "expires": self.finish_until or self.confirmed + LEASE_SECONDS,
            }),
            qos=1,
            retain=True,
        )

    def publish_still(self, image: Image.Image) -> None:
        """Send a single GIF frame on the retained Home Assistant image topic.

        Args:
            image: Slicer thumbnail or blank idle frame.
        """
        with BytesIO() as output:
            image.save(output, format="GIF")
            self.broker.publish(IMAGE_TOPIC, output.getvalue(), qos=1, retain=True)

    async def clear(self) -> None:
        """Invalidate the run before terminating work and discarding its files."""
        self.file = None
        self.position = None
        self.paused = False
        self.finish_until = 0.0
        self.pending_done = None
        self.elapsed = None
        self.completion = None
        self.run_id = ""
        self.phase = "idle"
        if not self.blank_image_sent:
            self.publish_still(Image.new("L", (64, 64)))
            self.blank_image_sent = True

        self.publish()
        if self.worker is not None:
            self.worker.cancel()
            with suppress(asyncio.CancelledError):
                await self.worker
            self.worker = None

        if self.directory is not None:
            self.directory.cleanup()
            self.directory = None

    def reference(self, value: str) -> URL:
        """Resolve an OctoPrint reference without forwarding credentials off-origin.

        Args:
            value: URL or relative path from the OctoPrint file record.

        Returns:
            A URL on the configured OctoPrint origin.

        Raises:
            ValueError: The URL would leave the configured origin or includes user information.
        """
        url = self.base.join(URL(value))
        if url.origin() != self.base.origin() or url.user is not None:
            raise ValueError("Unexpected OctoPrint asset origin")

        return url

    def thumbnail(self, data: bytes, directory: Path) -> None:
        """Commit one decoded thumbnail before publishing its availability.

        Args:
            data: Encoded slicer image.
            directory: Private asset directory for this run.
        """
        if self.phase != "idle":
            return

        with Image.open(BytesIO(data)) as source:
            fitted = ImageOps.contain(source.convert("RGBA"), (64, 64))
            canvas = Image.new("RGB", (64, 64))
            canvas.paste(
                fitted,
                ((64 - fitted.width) // 2, (64 - fitted.height) // 2),
                fitted,
            )
            canvas.save(directory / "thumb.tmp", format="PNG")

        (directory / "thumb.tmp").replace(directory / "thumbnail.png")
        self.publish_still(canvas)
        self.blank_image_sent = False
        self.phase = "thumbnail"
        self.publish()

    async def plugin_thumbnail(self, reference: str, directory: Path) -> None:
        """Load the file-specific slicer image independently of the G-code download.

        Args:
            reference: Asset reference supplied by OctoPrint.
            directory: Private asset directory for this run.
        """
        try:
            async with self.http.get(
                self.reference(reference),
                allow_redirects=False,
            ) as response:
                self.thumbnail(await response.read(), directory)
        except (aiohttp.ClientError, OSError, ValueError):
            LOGGER.info("Plugin thumbnail unavailable; trying embedded image")

    def embedded_thumbnail(
        self,
        header: bytearray,
        chunk: bytes,
        directory: Path,
    ) -> None:
        """Inspect the bounded file header for a complete embedded image block.

        Args:
            header: Accumulated head of the G-code download.
            chunk: Next bytes from the file.
            directory: Private asset directory for this run.
        """
        if self.phase != "idle" or len(header) >= HEADER_LIMIT:
            return

        offset = max(0, len(header) - 4)
        header.extend(chunk[: HEADER_LIMIT - len(header)])
        if header.find(b" end", offset) == -1:
            return

        for match in THUMBNAIL.finditer(header):
            with suppress(OSError, ValueError):
                self.thumbnail(base64.b64decode(match[1].replace(b";", b"")), directory)
                return

    async def download(self, url: URL, directory: Path, target: IO[bytes]) -> None:
        """Stream the selected file and display its first decodable header thumbnail.

        Args:
            target: Private spool owned by this acquisition attempt.
            url: Verified G-code download URL.
            directory: Private asset directory for this run.
        """
        header = bytearray()
        async with self.http.get(url, allow_redirects=False) as response:
            async for chunk in response.content.iter_chunked(65536):
                target.write(chunk)
                self.embedded_thumbnail(header, chunk, directory)

    async def produce(self, file: JobFile, directory: Path) -> None:
        """Fetch verified file references, render in a child, then announce the GIF.

        Args:
            file: Job identity reported by OctoPrint.
            directory: Private asset directory for this run.
        """
        try:
            await self.fetch_and_render(file, directory)
        except ValueError:
            LOGGER.warning("Unverified OctoPrint asset; skipping preview")
        except (aiohttp.ClientError, OSError) as exc:
            LOGGER.warning(
                "Preview acquisition failed (%s); retrying on next job check",
                type(exc).__name__,
            )
            self.worker = None

    async def fetch_and_render(self, file: JobFile, directory: Path) -> None:
        """Resolve the file-specific job assets and start one cancellable renderer.

        Args:
            file: Job identity reported by OctoPrint.
            directory: Private asset directory for this run.
        """
        record = await self.file_record(file)
        if record is None:
            return

        operations = []
        if record.thumbnail:
            operations.append(self.plugin_thumbnail(record.thumbnail, directory))
        if download := record.refs.get("download"):
            url = self.reference(download)
            expected = self.base / "downloads" / "files" / file.origin / file.path
            if url.path == expected.path:
                operations.append(self.download_and_render(file, url, directory))

        # A failed download can still have a usable slicer thumbnail.
        results = await asyncio.gather(*operations, return_exceptions=True)
        for result in results:
            if isinstance(result, BaseException):
                raise result

    async def file_record(self, file: JobFile) -> FileRecord | None:
        """Verify the storage entry still has the selected path, timestamp and length.

        Args:
            file: Identity from the active job API.

        Returns:
            The matching entry, or None if the file changed.

        Raises:
            aiohttp.ClientError: The file record request failed.
            ValueError: OctoPrint returned an invalid file record.
        """  # ruff: ignore[docstring-extraneous-exception] — File record requests propagate HTTP and validation errors.
        url = self.base / "api" / "files" / file.origin / file.path
        async with self.http.get(url, allow_redirects=False) as response:
            record = await response.json()

        if JobFile.model_validate(record) != file:
            return None

        return FileRecord.model_validate(record)

    async def download_and_render(self, file: JobFile, url: URL, directory: Path) -> None:
        """Prepare one job's build stages and turntable in a cancellable worker.

        Args:
            file: Identity of the active file.
            url: Verified file download URL.
            directory: Private asset directory for this print run.

        Raises:
            aiohttp.ClientError: The download or file metadata request failed.
            OSError: The spool or rendering worker is unavailable.
            ValueError: OctoPrint returned invalid file metadata.
        """  # ruff: ignore[docstring-extraneous-exception] — The downloader propagates HTTP, validation and spool errors.
        with NamedTemporaryFile(dir=SPOOL_DIRECTORY, suffix=".gcode") as target:
            await self.download(url, directory, target.file)
            if target.tell() != file.size or await self.file_record(file) is None:
                return

            target.flush()
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                str(Path(__file__).with_name("render.py")),
                target.name,
                str(directory / "render.tmp"),
            )
            try:
                if await process.wait():
                    LOGGER.warning(
                        "Unsupported or failed print render; keeping thumbnail",
                    )
                    return
            finally:
                if process.returncode is None:
                    with suppress(ProcessLookupError):
                        process.kill()
                    await process.wait()

        (directory / "render.tmp").replace(directory / "ready.gif")
        payload = (directory / "ready.gif").read_bytes()
        self.broker.publish(IMAGE_TOPIC, payload, qos=1, retain=True)
        self.blank_image_sent = False
        # The next job check confirms ownership before publishing the bed.
        self.phase = "ready"

    async def reconcile(
        self,
        *,
        fresh: bool,
        start: Event | None = None,
        done: Event | None = None,
    ) -> None:
        """Reconcile the selected job and any new lifecycle boundary.

        Args:
            fresh: Whether to invalidate a preceding run, even for the same file.
            start: Start event requiring confirmation by the job API.
            done: Success event requiring matching final job data.

        Raises:
            aiohttp.ClientError: The job request failed.
            OSError: The runtime directory cannot be prepared.
            ValueError: OctoPrint returned malformed JSON.
            KeyError: The job response lacks a printer state.
        """  # ruff: ignore[docstring-extraneous-exception] — Job checks propagate HTTP, decoding and directory errors.
        if fresh:
            await self.clear()

        async with self.http.get(
            self.base / "api" / "job",
            allow_redirects=False,
        ) as response:
            job = await response.json()

        state = job["state"]
        progress = job.get("progress") or {}
        if state not in ACTIVE and state != "Operational":
            await self.clear()
            return

        try:
            file = JobFile.model_validate(job["job"]["file"])
        except (ValidationError, KeyError, TypeError):
            await self.clear()
            return

        if start and not start.matches(file):
            await self.clear()
            return

        if state == "Operational" or (
            state == "Finishing" and (done or self.pending_done or self.finish_until)
        ):
            await self.finish(file, progress, done)
            return

        if event := done or self.pending_done:
            self.pending_done = event if self._matches_completion(event, time()) else None

        await self.update(file, progress, paused=state in {"Pausing", "Paused"})

    def _matches_completion(self, event: Event, now: float) -> bool:
        """Check the event against the current rendered run and its last observation.

        Args:
            event: New or pending completion event.
            now: Current Unix time in seconds.

        Returns:
            Whether the event still identifies a fresh success for this run.
        """
        earliest = max(int(self.started), now - CONFIRM_SECONDS)
        return (
            self.phase == "ready"
            and self.file is not None
            and now < self.confirmed + LEASE_SECONDS
            and event.name == "PrintDone"
            and event.matches(self.file)
            and earliest <= event.timestamp <= now + 1
            and event.duration is not None
            and event.duration >= (self.elapsed or 0)
        )

    async def finish(
        self,
        file: JobFile,
        progress: Mapping[str, object],
        event: Event | None,
    ) -> None:
        """Accept success only for a rendered run with a matching terminal observation.

        Args:
            file: Storage identity still selected in OctoPrint.
            progress: Final byte offset and print duration from the job API.
            event: Live completion event, if one arrived.
        """
        now = time()
        if file != self.file or (
            self.phase == "finished" and progress.get("filepos") != file.size
        ):
            await self.clear()
            return

        if self.phase == "finished" and now < self.finish_until:
            return

        # Either the event or the final job counters can reach us first.
        event = event or self.pending_done
        if event is None:
            if self.phase != "ready" or now - self.confirmed >= CONFIRM_SECONDS:
                await self.clear()
            return

        if event.duration is None or not self._matches_completion(event, now):
            await self.clear()
            return

        duration = int(event.duration)
        if progress.get("filepos") != file.size or progress.get("printTime") != duration:
            self.pending_done = event
            return

        self.pending_done = None
        self.phase = "finished"
        self.position = file.size
        self.paused = False
        self.completion = None
        self.finish_until = now + FINISH_SECONDS
        self.publish_still(Image.new("L", (64, 64)))
        self.blank_image_sent = True
        self.publish()

    async def update(
        self,
        file: JobFile,
        progress: Mapping[str, object],
        *,
        paused: bool,
    ) -> None:
        """Renew progress or replace the run when the file or its counters restart.

        Args:
            file: Confirmed active job.
            progress: OctoPrint file position and elapsed time data.
            paused: Whether the printer is pausing or paused.

        Raises:
            OSError: The runtime directory cannot be prepared.
        """  # ruff: ignore[docstring-extraneous-exception] — TemporaryDirectory propagates OS errors.
        elapsed = progress.get("printTime")
        offset = progress.get("filepos")
        position = offset if type(offset) is int and 0 <= offset <= file.size else None
        restarted = (
            isinstance(elapsed, int)
            and self.elapsed is not None
            and elapsed < self.elapsed
        ) or (
            position is not None
            and self.position is not None
            and position < self.position
        )
        if restarted or file != self.file or self.phase == "finished":
            await self.clear()
            self.file = file
            self.started = time()
            self.directory = TemporaryDirectory(dir=DIRECTORY, prefix=uuid4().hex + "-")
            directory = Path(self.directory.name)
            await asyncio.to_thread(directory.chmod, 0o750)
            self.run_id = directory.name

        if not (self.paused and paused):
            self.position = position
            self.completion = completion_percent(progress)

        self.paused = paused
        self.confirmed = time()
        if isinstance(elapsed, int):
            self.elapsed = elapsed

        if self.worker is None and self.directory is not None:
            self.worker = asyncio.create_task(
                self.produce(file, Path(self.directory.name)),
            )

        self.publish()


async def watch(listener: Listener, events: asyncio.Queue[Event | None]) -> None:
    """Reconcile events serially and sample file position while a job is active.

    Args:
        listener: Coordinator for the active print.
        events: Events delivered from the MQTT network thread.
    """
    last_start: Event | None = None
    while True:
        start = done = None
        active_poll = 1 if listener.pending_done else ACTIVE_POLL
        timeout = active_poll if listener.file else 30

        try:
            event = await asyncio.wait_for(events.get(), timeout=timeout)
        except TimeoutError:
            event = None

        if event is not None:
            if last_start and event.timestamp < last_start.timestamp:
                continue

            if event.name == "PrintStarted" and event != last_start:
                last_start = start = event
            elif event.ends(listener.file):
                if event.name != "PrintDone":
                    await listener.clear()
                    continue

                done = event

        try:
            await listener.reconcile(fresh=start is not None, start=start, done=done)
        except (aiohttp.ClientError, OSError, ValueError, KeyError, TypeError) as exc:
            LOGGER.warning("Cannot confirm print (%s)", type(exc).__name__)
            if (
                done
                or listener.pending_done
                or time() >= listener.confirmed + CACHE_SECONDS
            ):
                await listener.clear()


def clear_abandoned_downloads() -> None:
    """Remove private spool files left when systemd terminated the service."""
    for abandoned in SPOOL_DIRECTORY.glob("*.gcode"):
        abandoned.unlink(missing_ok=True)


async def run(settings: Settings) -> None:
    """Subscribe to print events and reconcile the selected job.

    Args:
        settings: Validated service credentials and endpoints.
    """
    loop = asyncio.get_running_loop()
    events: asyncio.Queue[Event | None] = asyncio.Queue()
    client = mqtt.Client(CallbackAPIVersion.VERSION2)
    client.username_pw_set(
        settings.mqtt_username,
        settings.mqtt_password.get_secret_value(),
    )

    def connect(
        broker: mqtt.Client,
        _data: object,
        _flags: object,
        reason: ReasonCode,
        _props: object,
    ) -> None:
        """Restore subscriptions and revalidate the print after a connection gap.

        Args:
            broker: Newly connected MQTT client.
            _data: Unused MQTT user data.
            _flags: Connection session flags.
            reason: Broker connection result.
            _props: Connection properties.
        """
        if not reason.is_failure:
            broker.subscribe([(f"octoPrint/event/{name}", 1) for name in EVENTS])
            loop.call_soon_threadsafe(events.put_nowait, None)

    def receive(_broker: mqtt.Client, _data: object, message: mqtt.MQTTMessage) -> None:
        """Deliver fresh lifecycle events to the serial reconciliation loop.

        Args:
            _broker: Receiving MQTT client.
            _data: Unused MQTT user data.
            message: OctoPrint event publication.
        """
        if message.retain:
            return

        try:
            payload = loads(message.payload)
            event = Event(
                timestamp=payload["_timestamp"],
                name=message.topic.rsplit("/", 1)[1],
                origin=payload.get("origin"),
                path=payload.get("path"),
                size=payload.get("size"),
                duration=payload.get("time"),
            )
        except (ValueError, KeyError, TypeError):
            LOGGER.warning("Invalid OctoPrint event on %s", message.topic)
            return

        loop.call_soon_threadsafe(events.put_nowait, event)

    client.on_connect = connect
    client.on_message = receive
    client.connect_async(settings.mqtt_host)
    client.loop_start()
    base = URL(str(settings.octoprint_url).rstrip("/") + "/")
    timeout = aiohttp.ClientTimeout(total=None, sock_connect=7, sock_read=15)
    headers = {"X-Api-Key": settings.octoprint_api_key.get_secret_value()}
    async with aiohttp.ClientSession(
        headers=headers,
        raise_for_status=True,
        timeout=timeout,
    ) as http:
        await asyncio.to_thread(clear_abandoned_downloads)
        listener = Listener(base, http, client)
        try:
            await watch(listener, events)
        finally:
            await listener.clear()
            client.disconnect()
            client.loop_stop()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run(Settings()))
