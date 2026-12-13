"""Class for the creation, caching, and management of artwork images."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
from pathlib import (
    Path,  # noqa: TC003 — DynamicContent resolves these annotations at runtime.
)
from re import Pattern
from re import compile as compile_regex
from threading import Thread
from time import monotonic
from typing import TYPE_CHECKING, Annotated, Any, ClassVar, Final, TypedDict

import aiohttp
import numpy as np
from content.base import GridView, StopType
from PIL import Image
from utils import const
from utils.config import SETTINGS
from wg_utilities.loggers import get_streaming_logger

from .dynamic_content import DynamicContent
from .setting import ParameterSetting, TransitionableParameterSetting

if TYPE_CHECKING:
    from collections.abc import Generator

    from numpy.typing import DTypeLike, NDArray

LOGGER = get_streaming_logger(__name__)


class TrackMeta(TypedDict):
    """Type definition for the track metadata."""

    title: str | None
    album: str | None
    artist: str | None
    album_artwork_url: str | None


_INITIAL_TRACK_META: Final[TrackMeta] = {
    "title": "",
    "album": "",
    "artist": "",
    "album_artwork_url": "",
}


@dataclass(kw_only=True, slots=True)
class NowPlaying(DynamicContent):
    """Class for the creation, caching, and management of artwork images."""

    ARTWORK_DIRECTORY: ClassVar[Path] = SETTINGS.artwork_dir

    ALPHANUM_PATTERN: ClassVar[Pattern[str]] = compile_regex(r"[\W_]+")

    IS_OPAQUE: ClassVar[bool] = True

    track_metadata: Annotated[TrackMeta, ParameterSetting(icon="")] = field(
        default_factory=_INITIAL_TRACK_META.copy,
        repr=False,
    )

    size: Annotated[
        int,
        TransitionableParameterSetting(
            transition_rate=0.1,
            minimum=4,
            maximum=64,
            strict=True,
            icon="mdi:resize",
            unit_of_measurement="px",
            display_mode="slider",
        ),
    ] = const.MATRIX_WIDTH

    _scaled_image: tuple[GridView, GridView] | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
    )
    _current_image: tuple[tuple[Path, str], GridView] | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
    )
    _download_thread: Thread | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
    )
    _retry_after: tuple[tuple[Path, str], float] | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
    )

    def get_content(self) -> GridView:
        """Render cached artwork at the selected size while new artwork loads.

        Returns:
            An RGBA frame matching the current render dimensions.
        """
        size = self.size
        if self.width != size or self.height != size:
            self.width = self.height = size
            self.pixels = self.zeros()

        track = self.track_metadata
        if not (path := self.file_path) or not (url := track.get("album_artwork_url")):
            return self.pixels

        if track is not self.track_metadata:
            return self.pixels

        key = (path, url)
        if self._current_image is not None and self._current_image[0] == key:
            source = self._current_image[1]
            if source.shape[:2] == (size, size):
                return source

            if (
                self._scaled_image is None
                or self._scaled_image[0] is not source
                or self._scaled_image[1].shape[:2] != (size, size)
            ):
                image = Image.fromarray(source.astype(np.uint8, copy=False))
                self._scaled_image = (source, np.array(image.resize((size, size))))

            return self._scaled_image[1]

        if (self._download_thread is None or not self._download_thread.is_alive()) and (
            self._retry_after is None
            or self._retry_after[0] != key
            or monotonic() >= self._retry_after[1]
        ):
            self._download_thread = Thread(
                target=self._load_artwork,
                args=(key,),
                name="artwork-download",
                daemon=True,
            )
            self._download_thread.start()

        return self.pixels

    def _load_artwork(self, key: tuple[Path, str]) -> None:
        """Load one metadata snapshot without blocking rendering or mixing tracks.

        Args:
            key: Local cache path and source URL for the same track.
        """
        path, url = key
        try:  # noqa: PLW0717 — Cache reads and download fallback share one failure/backoff path.
            try:
                pixels = np.load(path, allow_pickle=False)
            except (OSError, ValueError):
                pixels = asyncio.run(self._download(url))
                path.parent.mkdir(parents=True, exist_ok=True)
                np.save(path, pixels)

        except Exception as error:  # noqa: BLE001 — Any worker failure must back off without logging signed URLs.
            self._retry_after = (key, monotonic() + 30)
            reason = (
                f"HTTP {error.status}"
                if isinstance(error, aiohttp.ClientResponseError)
                else type(error).__name__
            )
            LOGGER.warning("Failed to load artwork for %s (%s)", path, reason)
        else:
            self._current_image = (key, pixels)

    @staticmethod
    async def _download(url: str) -> GridView:
        """Download full-panel artwork for reuse across display sizes.

        Args:
            url: Source artwork URL.

        Returns:
            Full-panel RGBA pixels.

        """
        async with (
            aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session,
            session.get(url) as response,
        ):
            response.raise_for_status()
            artwork_bytes = await response.read()

        with Image.open(BytesIO(artwork_bytes)) as image:
            return np.array(
                image.resize((const.MATRIX_WIDTH, const.MATRIX_HEIGHT)).convert("RGBA"),
            )

    def refresh_content(self) -> Generator[None, None, None]:
        """Release the display when the selected player has no usable artwork.

        Yields:
            A frame while artwork is available or loading.
        """
        retry = self._retry_after
        if not (url := self.artwork_uri) or (
            retry and retry[0][1] == url and monotonic() < retry[1]
        ):
            self.stop(StopType.EXPIRED)
            self._current_image = None
            self._scaled_image = None
            return

        yield

    def zeros(self, *, dtype: DTypeLike = np.int_) -> NDArray[Any]:
        """Return a grid of zeros."""
        return np.zeros((self.height, self.width, 4), dtype=dtype)

    @property
    def artist_directory(self) -> str:
        """Group artwork by artist when the player provides one.

        Returns:
            A non-empty directory name for the cache.
        """
        return self.ALPHANUM_PATTERN.sub("", self.artist or "").lower() or "unknown"

    @property
    def filename(self) -> str | None:
        """Identify artwork by its URL, with an optional album name.

        Returns:
            Cache filename or None if no artwork is available.
        """
        if not (url := self.artwork_uri):
            return None

        album = self.ALPHANUM_PATTERN.sub("", self.album or "").lower() or "artwork"
        artwork_id = sha256(url.encode()).hexdigest()[:16]

        return f"{album}-{artwork_id}.npy"

    @property
    def file_path(self) -> Path | None:
        """Local path to the artwork image.

        Returns:
            Fully qualified path or None if no artwork is available.
        """
        if not (filename := self.filename):
            return None

        return self.ARTWORK_DIRECTORY / self.artist_directory / filename

    @property
    def album(self) -> str | None:
        """Album name."""
        return self.track_metadata.get("album")

    @property
    def artist(self) -> str | None:
        """Artist name."""
        return self.track_metadata.get("artist")

    @property
    def artwork_uri(self) -> str | None:
        """URL of the artwork."""
        return self.track_metadata.get("album_artwork_url")

    @property
    def title(self) -> str | None:
        """Title of the track."""
        return self.track_metadata.get("title")

    def __hash__(self) -> int:
        """Return the hash of the object."""
        return hash((self.artist, self.album, self.artwork_uri))

    def __str__(self) -> str:
        """Return the string representation of the object."""
        return self.__repr__()

    def __repr__(self) -> str:
        """Describe the track without exposing the signed artwork URL.

        Returns:
            A human-readable description of the current track.
        """
        return f"{self.__class__.__name__}({self.artist}, {self.album}, {self.title})"
