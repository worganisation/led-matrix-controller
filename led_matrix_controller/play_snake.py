"""Run autonomous Snake in the desktop emulator without a connection to MQTT."""

from __future__ import annotations

from signal import pause
from time import monotonic, sleep
from typing import TYPE_CHECKING

from content import Snake
from models import Matrix
from RGBMatrixEmulator import RGBMatrix
from utils import MqttClient, const, mtrx

if TYPE_CHECKING:
    from opentelemetry.trace import Span


class DesktopMatrix(Matrix):
    """Supply the VSync pacing the desktop emulator omits."""

    def swap_canvas(
        self,
        content: mtrx.Canvas | None = None,
        /,
        *,
        span: Span | None = None,
    ) -> None:
        """Show one frame for the configured display interval.

        Args:
            content: Prepared alert frame or the current drawing canvas.
            span: Optional frame trace.
        """
        started = monotonic()
        super().swap_canvas(content, span=span)
        sleep(max(0, started + const.TICK_LENGTH - monotonic()))


def main() -> None:
    """Show the autonomous simulation until the desktop emulator is stopped.

    Raises:
        RuntimeError: If the native LED panel driver is loaded.
    """
    if mtrx.RGBMatrix is not RGBMatrix:
        raise RuntimeError("Desktop Snake requires RGBMatrixEmulator")

    game = Snake()
    matrix = DesktopMatrix(mqtt_client=MqttClient(connect=False), content_works_with={})
    matrix.register_content(game)
    matrix.request_content({"id": game.id, "priority": 3})

    try:
        pause()
    finally:
        matrix.request_content({"id": game.id, "priority": None})


if __name__ == "__main__":
    main()
