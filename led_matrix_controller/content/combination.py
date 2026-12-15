"""Display the time."""

from __future__ import annotations

from collections.abc import (
    Callable,  # ruff: ignore[typing-only-standard-library-import] — DynamicContent resolves dataclass hints at runtime.
)
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Annotated, Any

import numpy as np
from numpy.typing import (
    NDArray,  # ruff:ignore[typing-only-third-party-import] — DynamicContent resolves field annotations at runtime.
)
from wg_utilities.loggers import get_streaming_logger

from .audio_visualiser import AudioVisualiser
from .base import StopType
from .clock import Clock
from .dynamic_content import DynamicContent
from .setting import ParameterSetting

if TYPE_CHECKING:
    from collections.abc import Generator

    from content.base import GridView
    from numpy.typing import DTypeLike
    from utils.helpers import AudioStyle

LOGGER = get_streaming_logger(__name__)


def _advance_layer(
    layer: DynamicContent,
    frames: Generator[None, None, None],
    background: AudioStyle | None,
) -> AudioStyle | None:
    """Advance one layer with the audio background drawn so far in this frame.

    Args:
        layer: Content being rendered.
        frames: Frame iterator for this layer.
        background: Audio style behind this layer, if present.

    Returns:
        The audio style behind the next layer.

    Raises:
        StopIteration: The layer has finished playback.
    """  # ruff: ignore[docstring-extraneous-exception] — next() propagates StopIteration.
    if isinstance(layer, Clock):
        layer.background_style = background
        try:
            next(frames)
        finally:
            layer.background_style = None
    else:
        next(frames)

    return layer.style if isinstance(layer, AudioVisualiser) else background


@dataclass(kw_only=True, slots=True)
class Combination(DynamicContent):
    """Combination of multiple content models."""

    content: Annotated[
        tuple[DynamicContent, ...],
        ParameterSetting(
            payload_modifier=DynamicContent.get_many,
            strict=False,
            invoke_settings_callback=True,
            icon="mdi:vector-combine",
        ),
    ] = ()

    clock_override: tuple[int, NDArray[np.bool_]] | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
    )

    on_child_finished: Callable[[Combination, DynamicContent], None] | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
    )

    multiple_opaque: bool = False
    """Whether there are multiple opaque content models.

    If more than 1 content model is opaque, the mask to ignore the BG color can't be applied.
    Instead, `self.pixels` must be reset to `self.zeros()` before each tick.

    Normally, the single opaque model will be the first in the list and thus its background
    will overwrite the previous array.
    """

    none_opaque: bool = False
    """Whether there are no opaque content models."""

    def __post_init__(self) -> None:
        """Derive the instance id."""
        DynamicContent.__post_init__(self)

        for c in self.content:
            c.active = True

        self.setting_update_callback(update_setting="content")

    def get_content(self) -> GridView:
        """Get the content."""
        return self.pixels

    def get_content_chains(
        self,
        *,
        force_active: bool = False,
    ) -> dict[str, Generator[None, None, None]]:
        """Build iterators without reviving withdrawn layers.

        Args:
            force_active: Start all requested children on group activation.

        Returns:
            Child iterators keyed by display ID.
        """
        content_chains = {}
        for content in self.content:
            if force_active and content.stop_reason not in {
                StopType.CANCEL,
                StopType.EXPIRED,
            }:
                content.active = True

            if content.active:
                content.stop_reason = None

            content_chains[content.id] = content.chain_generators()

        LOGGER.debug("Content chains: %s", ", ".join(content_chains.keys()))

        return content_chains

    def refresh_content(self) -> Generator[None, None, None]:
        """Composite each frame in layer order.

        Yields:
            A display tick with the visible clock strokes tracked for this frame.
        """
        content_chains = self.get_content_chains(force_active=True)

        try:
            while self.active:
                for content_id in set(content_chains).difference(self.content_ids):
                    content_chains.pop(content_id).close()

                if self.multiple_opaque or self.none_opaque:
                    self.pixels.fill(0)

                self.clock_override = None
                background = None
                for content in self.content:
                    if content.id not in content_chains:
                        if content.stop_reason not in {StopType.CANCEL, StopType.EXPIRED}:
                            content.active = True
                            content.stop_reason = None

                        content_chains[content.id] = content.chain_generators()

                    try:
                        background = _advance_layer(
                            content,
                            content_chains[content.id],
                            background,
                        )
                    except StopIteration:
                        if self.on_child_finished is None:
                            self.remove_child(content)
                        else:
                            self.on_child_finished(self, content)

                        del content_chains[content.id]
                        break

                    self._composite(content)

                yield
        finally:
            for chain in content_chains.values():
                chain.close()

    def remove_child(self, child: DynamicContent) -> None:
        """Retire a completed layer without restarting the other iterators.

        Args:
            child: Layer whose generator ended.

        Raises:
            RuntimeError: If the layer stopped while still active.
        """
        if child.active:
            raise RuntimeError(f"Content {child.id} stopped unexpectedly")

        self.update_setting(
            "content",
            tuple(c for c in self.content if c is not child),
            invoke_callback=True,
        )

    def _composite(self, content: DynamicContent) -> None:
        """Draw a child frame at its current position.

        Args:
            content: Child supplying the next frame.
        """
        pixels = content.get_content()
        x, y = content.position
        height, width = pixels.shape[:2]
        destination = self.pixels[y : y + height, x : x + width]
        if not self.multiple_opaque and content.IS_OPAQUE:
            if pixels.shape != self.pixels.shape:
                self.pixels.fill(0)

            self.clock_override = None
            destination[:] = pixels
            return

        mask = np.any(pixels != (0, 0, 0, 0), axis=-1)
        destination[mask] = pixels[mask]

        if isinstance(content, Clock) and content.independent_brightness:
            visible = np.zeros(self.pixels.shape[:2], dtype=np.bool_)
            visible[y : y + height, x : x + width] = mask
            self.clock_override = content.brightness, visible
        elif self.clock_override is not None:
            # A later layer owns covered strokes, even when it is also white.
            self.clock_override[1][y : y + height, x : x + width][mask] = False

    def setting_update_callback(self, update_setting: str | None = None) -> None:
        """Change the opaque flag if necessary."""
        if update_setting == "content":
            if len(self.content) <= 1:
                self.stop(StopType.TRANSFORM_REQUIRED)
                return

            opaque = [c for c in self.content if c.IS_OPAQUE]

            # If there is more than one opaque content model or the single opaque model is not
            # the first one (and would thus overwrite the previous array)
            self.multiple_opaque = len(opaque) > 1 or (
                len(opaque) == 1 and opaque[0] != self.content[0]
            )

            self.none_opaque = len(opaque) == 0

            LOGGER.debug(
                "Setting %r changed to %r, updated `multiple_opaque` to %s",
                update_setting,
                tuple((c.id, c.IS_OPAQUE) for c in self.content),
                self.multiple_opaque,
            )

            try:
                # Force an update for the "current content" topics
                self.settings[update_setting].matrix.publish_attributes()
            except AttributeError:
                LOGGER.debug(
                    "Setting %r does not have a `matrix` attribute",
                    update_setting,
                )

    def zeros(self, *, dtype: DTypeLike = np.int_) -> NDArray[Any]:
        """Return a grid of zeros."""
        return np.zeros((self.height, self.width, 4), dtype=dtype)

    @property
    def content_ids(self) -> tuple[str, ...]:
        """Content IDs."""
        return tuple(c.id for c in self.content)
