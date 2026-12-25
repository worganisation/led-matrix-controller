"""Preview the full-panel automata without a connection to MQTT."""

from __future__ import annotations

from argparse import ArgumentParser
from signal import pause
from time import monotonic, sleep
from typing import TYPE_CHECKING

from content import Snake
from content.automata import SCENES
from models import Matrix
from RGBMatrixEmulator import RGBMatrix
from utils import MqttClient, const, mtrx
from utils.helpers import camel_to_kebab_case

if TYPE_CHECKING:
    from content.automaton import Automaton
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
    available: tuple[type[Automaton], ...] = (Snake, *SCENES)
    scenes = {camel_to_kebab_case(cls.__name__): cls for cls in available}
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("scene", choices=scenes, nargs="?", default="snake")
    selected = parser.parse_args().scene

    if mtrx.RGBMatrix is not RGBMatrix:
        raise RuntimeError("Desktop preview requires RGBMatrixEmulator")

    game = scenes[selected]()
    matrix = DesktopMatrix(mqtt_client=MqttClient(connect=False), content_works_with={})
    matrix.register_content(game)
    matrix.request_content({"id": game.id, "priority": 3})

    try:
        pause()
    finally:
        matrix.request_content({"id": game.id, "priority": None})


if __name__ == "__main__":
    main()
