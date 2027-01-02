"""MQTT-controlled LED matrix content library and display service."""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING, Any

from content import (
    AudioVisualiser,
    Clock,
    Combination,
    GifViewer,
    ImageViewer,
    NowPlaying,
    RainingGrid,
    Snake,
    Sorter,
)
from content.automata import SCENES
from content.current_print import CurrentPrint
from content.dynamic_content import DynamicContent
from content.print_progress import PrintProgress
from models import Matrix
from PIL import Image
from utils import MqttClient, const
from utils.config import SETTINGS
from utils.mqtt_discovery import register_discovery
from utils.tracing import display_tracer
from wg_utilities.loggers import get_streaming_logger

LOGGER = get_streaming_logger(__name__)

if TYPE_CHECKING:
    from content.base import ContentBase


def get_library() -> tuple[ContentBase[Any], ...]:
    """Construct the display content library.

    Returns:
        The content objects managed by the matrix scheduler.
    """
    return (
        Clock(),
        CurrentPrint(),
        PrintProgress(),
        Combination(),
        GifViewer(path=Path("door/animated.gif"), frame_multiplier=2),
        GifViewer(path=Path("alert/bell.gif"), frame_multiplier=10),
        ImageViewer(path=Path("door/closed.bmp"), display_seconds=5),
        NowPlaying(),
        RainingGrid(),
        Sorter(),
        Snake(),
        *(scene() for scene in SCENES),
        AudioVisualiser(),
    )


def main() -> None:
    """Run the MQTT-controlled display and its configured trace exporter."""
    mqtt_client = MqttClient(connect=True)

    # Register image decoders while the process can still traverse the virtualenv.
    Image.preinit()
    library = get_library()

    works_with: dict[type[ContentBase[Any]], set[type[ContentBase[Any]]]] = {
        Clock: {
            RainingGrid,
            Sorter,
            NowPlaying,
            AudioVisualiser,
            CurrentPrint,
            PrintProgress,
        },
        CurrentPrint: {Clock, PrintProgress, RainingGrid},
        PrintProgress: {Clock, CurrentPrint, RainingGrid},
        GifViewer: set(),
        ImageViewer: set(),
        NowPlaying: {Clock},
        RainingGrid: {AudioVisualiser, Clock, CurrentPrint, PrintProgress},
        Sorter: {Clock},
        AudioVisualiser: {Clock, RainingGrid},
        Snake: set(),
        **{scene: set() for scene in SCENES},
    }

    matrix = Matrix(
        mqtt_client=mqtt_client,
        content_works_with=works_with,
        tracer=display_tracer(
            str(url) if (url := SETTINGS.otel_exporter_otlp_traces_endpoint) else None,
        ),
    )
    matrix.register_content(*library)

    audio = next(item for item in library if isinstance(item, AudioVisualiser))
    mqtt_client.add_topic_callback(
        f"/{const.HOSTNAME}/{audio.id}/track",
        audio.receive_track,
        qos=1,
    )

    preview = next(item for item in library if isinstance(item, CurrentPrint))
    progress = next(item for item in library if isinstance(item, PrintProgress))
    preview.attach(
        mqtt_client,
        lambda priority: matrix.request_content({"id": preview.id, "priority": priority}),
        progress.update_progress,
    )

    dynamic_content = (item for item in library if isinstance(item, DynamicContent))
    register_discovery(mqtt_client, (matrix, *dynamic_content))

    mqtt_client.loop_forever()


if __name__ == "__main__":
    try:
        main()
    except Exception as err:
        LOGGER.critical("Unhandled %s in main", type(err).__name__, exc_info=True)

        with suppress(Exception):
            Matrix(
                mqtt_client=MqttClient(connect=False),
                content_works_with={},
            ).clear_matrix()
        raise
