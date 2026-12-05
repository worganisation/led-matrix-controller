"""A separately selectable bottom-row progress indicator for OctoPrint jobs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Annotated

import numpy as np
from content.base import GridView, StopType
from content.dynamic_content import DynamicContent
from content.setting import ParameterSetting
from utils import const

if TYPE_CHECKING:
    from collections.abc import Generator


@dataclass(slots=True, kw_only=True)
class PrintProgress(DynamicContent):
    """Draw the completed fraction of the current print across the bottom row."""

    height: int = 1
    x_pos: int = 0
    y_pos: int = const.MATRIX_HEIGHT - 1
    enabled: Annotated[
        bool,
        ParameterSetting(icon="mdi:progress-helper", invoke_settings_callback=True),
    ] = True
    _completion: float | None = field(default=None, repr=False)
    _requested: bool = field(default=False, repr=False)

    def update_progress(self, completion: float | None) -> None:
        """Replace the bar pixels and schedule or retire this layer as needed.

        Args:
            completion: Confirmed completion percentage, or None when unavailable.
        """
        if completion != self._completion:
            self._completion = completion
            pixels = np.full((1, self.width, 4), (22, 28, 28, 255), dtype=np.int_)
            if completion is not None:
                pixels[:, : round(self.width * completion / 100)] = (101, 255, 222, 255)
            self.pixels = pixels

        requested = completion is not None and self.enabled
        if self._requested != requested:
            self._requested = requested
            self.settings["enabled"].matrix.request_content({
                "id": self.id,
                "priority": 4 if requested else None,
            })

    def setting_update_callback(self, update_setting: str | None = None) -> None:
        """Apply the bar visibility switch to the current print.

        Args:
            update_setting: Name of the changed content setting.
        """
        if update_setting == "enabled":
            self.update_progress(self._completion)

    def refresh_content(self) -> Generator[None, None, None]:
        """Expire idle selections or yield the latest progress frame.

        Yields:
            A display tick while progress is available and enabled.
        """
        if self._completion is None or not self.enabled:
            self.stop(StopType.EXPIRED)
            return

        yield

    def get_content(self) -> GridView:
        """Return the current row for standalone or combined playback.

        Returns:
            One row of RGBA pixels.
        """
        return self.pixels
