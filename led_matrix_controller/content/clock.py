"""Display the time."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum, auto
from functools import lru_cache
from typing import TYPE_CHECKING, Annotated, Final, cast

import numpy as np
from content.base import GridView  # ruff:ignore[typing-only-third-party-import]
from utils import const
from utils.helpers import AudioStyle

from .dynamic_content import DynamicContent
from .setting import ParameterSetting

if TYPE_CHECKING:
    from collections.abc import Generator


class ClockLayout(StrEnum):
    """Select a fixed clock placement, follow the scene or use manual controls."""

    AUTO = auto()
    COMPACT = auto()
    CENTRED = auto()
    CUSTOM = auto()


class Symbol:
    """Symbols for the clock."""

    WIDTH: Final[int] = 3
    HEIGHT: Final[int] = 5

    N0 = np.array([[0, 1, 0], [1, 0, 1], [1, 0, 1], [1, 0, 1], [0, 1, 0]])

    N1 = np.array([[0, 1, 0], [1, 1, 0], [0, 1, 0], [0, 1, 0], [1, 1, 1]])

    N2 = np.array([[1, 1, 1], [0, 0, 1], [1, 1, 1], [1, 0, 0], [1, 1, 1]])

    N3 = np.array([[1, 1, 1], [0, 0, 1], [1, 1, 1], [0, 0, 1], [1, 1, 1]])

    N4 = np.array([[1, 0, 1], [1, 0, 1], [1, 1, 1], [0, 0, 1], [0, 0, 1]])

    N5 = np.array([[1, 1, 1], [1, 0, 0], [1, 1, 1], [0, 0, 1], [1, 1, 1]])

    N6 = np.array([[1, 1, 1], [1, 0, 0], [1, 1, 1], [1, 0, 1], [1, 1, 1]])

    N7 = np.array([[1, 1, 1], [0, 0, 1], [0, 1, 0], [1, 0, 0], [1, 0, 0]])

    N8 = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1], [1, 0, 1], [1, 1, 1]])

    N9 = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1], [0, 0, 1], [1, 1, 1]])

    COLON = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 0], [0, 1, 0], [0, 0, 0]])

    PADDING = np.array([[0], [0], [0], [0], [0]])

    @staticmethod
    @lru_cache(maxsize=12)
    def get(v: str, scale: tuple[int, int] = (2, 2)) -> GridView:
        """Gt an array representation of the symbol."""
        if v == ":":
            symbol = Symbol.COLON
        elif v == " ":
            symbol = Symbol.PADDING
        else:
            symbol = cast("GridView", getattr(Symbol, f"N{v}"))

        return np.kron(symbol, np.ones(scale, dtype=np.int_))


@dataclass(kw_only=True, slots=True)
class Clock(DynamicContent):
    """Display the time."""

    colormap: GridView = field(
        default_factory=lambda: np.array(
            [(0, 0, 0, 0), (255, 255, 255, 255)],
            dtype=np.uint8,
        ),
        init=False,
        repr=False,
    )

    independent_brightness: Annotated[
        bool,
        ParameterSetting(icon="mdi:brightness-percent"),
    ] = False

    brightness: Annotated[
        int,
        ParameterSetting(
            minimum=1,
            maximum=100,
            icon="mdi:brightness-percent",
            unit_of_measurement="%",
        ),
    ] = 50

    layout: Annotated[
        ClockLayout,
        ParameterSetting(icon="mdi:clock-outline"),
    ] = ClockLayout.AUTO

    background_style: AudioStyle | None = field(default=None, init=False, repr=False)
    _frame_layout: ClockLayout = field(default=ClockLayout.CUSTOM, init=False, repr=False)

    scale: Annotated[
        int,
        ParameterSetting(
            minimum=1,
            maximum=2,
            icon="mdi:relative-scale",
            unit_of_measurement="",
        ),
    ] = 2

    def __post_init__(self) -> None:
        """Initialise the manual placement and the first clock frame."""
        DynamicContent.__post_init__(self)
        self.height = self.scale * Symbol.HEIGHT
        self.width = self.scale * (8 * Symbol.WIDTH + 3)
        self.pixels = self.zeros()
        self.x_pos, self.y_pos = self._centre()

        # Retained custom coordinates can arrive before their scale or under a fixed layout.
        # Clamp them at draw time using the dimensions of the actual frame.
        for axis in ("x_pos", "y_pos"):
            self.settings[axis].payload_modifier = None

    def _centre(self) -> tuple[int, int]:
        """Centre the current digits on the panel.

        Returns:
            Horizontal and vertical offsets in pixels.
        """
        return (
            (const.MATRIX_WIDTH - self.width) // 2,
            (const.MATRIX_HEIGHT - self.height) // 2,
        )

    @property
    def position(self) -> tuple[int, int]:
        """Locate the rendered digits without overwriting the manual coordinates.

        Returns:
            The selected origin or the bounded custom position.
        """
        if self._frame_layout is ClockLayout.COMPACT:
            return 18, 1

        if self._frame_layout is ClockLayout.CENTRED:
            return self._centre()

        return super(Clock, self).position

    def _resolve_layout(self) -> ClockLayout:
        """Resolve automatic placement for the current background.

        Returns:
            A fixed or manual layout for this frame.
        """
        if (layout := self.layout) is not ClockLayout.AUTO:
            return layout

        if self.background_style in {AudioStyle.RAVE, AudioStyle.GODZILLA_VS_KONG}:
            return ClockLayout.COMPACT

        return ClockLayout.CENTRED

    def refresh_content(self) -> Generator[None, None, None]:
        """Render changes of time or layout together on the display thread.

        Yields:
            A frame with the clock at its selected position and size.
        """
        previous = None
        while self.active:
            self._frame_layout = self._resolve_layout()
            self.background_style = None

            scale = self.scale
            if self._frame_layout is not ClockLayout.CUSTOM:
                scale = 1 if self._frame_layout is ClockLayout.COMPACT else 2

            now_str = self.now_str()
            if (now_str, scale) != previous:
                self._draw(now_str, scale)
                previous = now_str, scale

            yield

    def _draw(self, now_str: str, scale: int) -> None:
        """Build the digits and their spacing at one consistent scale.

        Args:
            now_str: Time to display.
            scale: Pixel size of each symbol cell.
        """
        arrays = []
        for i, c in enumerate(now_str):
            arrays.append(Symbol.get(c, (scale, scale)))

            if c.isnumeric() and i + 1 < len(now_str) and now_str[i + 1].isnumeric():
                arrays.append(Symbol.get(" ", (scale, scale)))

        self.pixels = np.hstack(arrays)
        self.height, self.width = self.pixels.shape

    @staticmethod
    def now_str() -> str:
        """Return the current time as a string."""
        return datetime.now().strftime("%H:%M:%S")  # ruff:ignore[call-datetime-now-without-tzinfo]
