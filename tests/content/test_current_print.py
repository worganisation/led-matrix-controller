"""Exercise preview playback, expiry and the clock compositor."""

from __future__ import annotations

from threading import Event
from time import time
from typing import TYPE_CHECKING
from unittest.mock import Mock

import numpy as np
import pytest
from content import Clock, Combination, RainingGrid, base, current_print
from content.base import StopType
from content.current_print import CurrentPrint, decode_frames
from content.print_progress import PrintProgress
from content.raining_grid import State
from models.matrix import Matrix
from PIL import Image

if TYPE_CHECKING:
    from pathlib import Path

    from content.base import GridView


def test_finished_print_releases_clock_and_expires_on_reselection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A real decoded preview can yield to the clock and expire on a later selection.

    Args:
        tmp_path: Isolated runtime directory.
        monkeypatch: Scoped replacements for the content registry and asset directory.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(current_print, "DIRECTORY", tmp_path)
    preview = CurrentPrint()
    clock = Clock(priority=15)
    run = "a" * 32 + "-print"
    directory = tmp_path / run
    directory.mkdir()
    Image.new("RGB", (64, 64), "red").save(directory / "thumbnail.png")
    queued = Event()

    def queue(priority: float | None) -> None:
        """Report display readiness and emulate the scheduler's release of this child.

        Args:
            priority: Requested queue priority, or None to release the item.
        """
        if priority is None:
            preview.stop(StopType.CANCEL)
        else:
            preview.priority = priority
            queued.set()

    bar = PrintProgress()
    scheduler = Mock()
    bar.settings["enabled"].matrix = scheduler
    preview.attach(Mock(), queue, bar.update_progress)
    preview.receive({
        "run": run,
        "phase": "idle",
        "expires": time() + 90,
        "completion": 25,
    })
    scheduler.request_content.assert_called_once_with({"id": bar.id, "priority": 4})
    assert bar.position == (0, 63)
    assert np.count_nonzero(bar.get_content()[0, :, 0] == 101) == 16

    preview.receive({
        "run": run,
        "phase": "thumbnail",
        "expires": time() + 90,
        "completion": 50,
    })
    assert queued.wait(3)
    combo = Combination(content=(preview, clock, bar), priority=4)
    frames = iter(combo)
    next(frames)
    clock_pixels = np.any(clock.get_content() != (0, 0, 0, 0), axis=-1)
    x, y = clock.position
    clock_area = combo.pixels[y : y + clock.height, x : x + clock.width]
    assert clock_pixels.any()
    assert np.array_equal(clock_area[clock_pixels], clock.get_content()[clock_pixels])
    assert tuple(combo.pixels[-2, -1]) == (255, 0, 0, 255)
    assert np.array_equal(combo.pixels[-1], bar.get_content()[0])
    assert np.count_nonzero(combo.pixels[-1, :, 0] == 101) == 32

    preview.receive({"run": "", "phase": "idle", "expires": 0})
    list(frames)
    scheduler.request_content.assert_called_with({"id": bar.id, "priority": None})
    assert combo.content_ids == ("clock",)
    assert clock.priority == 15
    with pytest.raises(StopIteration):
        next(iter(preview))
    assert preview.stop_reason == StopType.EXPIRED


def test_progress_visibility_during_a_print(monkeypatch: pytest.MonkeyPatch) -> None:
    """Restore the latest progress when the independent switch turns back on.

    Args:
        monkeypatch: Isolate the content registry for this display.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    bar = PrintProgress()
    scheduler = Mock()
    bar.settings["enabled"].matrix = scheduler
    bar.update_progress(25)
    bar.settings["enabled"].on_message(raw_payload=False)
    scheduler.request_content.assert_called_with({"id": bar.id, "priority": None})
    bar.update_progress(75)
    with pytest.raises(StopIteration):
        next(iter(bar))

    bar.settings["enabled"].on_message(raw_payload=True)
    scheduler.request_content.assert_called_with({"id": bar.id, "priority": 4})
    assert np.count_nonzero(bar.get_content()[0, :, 0] == 101) == 48


def test_decode_centres_the_palette_and_preserves_timing(tmp_path: Path) -> None:
    """A half-size render keeps both aspect and animation timing when recoloured.

    Args:
        tmp_path: Isolated runtime directory.
    """
    path = tmp_path / "ready.gif"
    first = Image.new("L", (64, 64), 255)
    second = Image.new("L", (64, 64), 128)
    first.save(path, save_all=True, append_images=[second], duration=[100, 200], loop=0)
    frames, deadlines = decode_frames(path, 50, (255, 128, 0))
    assert deadlines == (100, 300)
    assert tuple(frames[0][16, 16]) == (255, 128, 0, 255)
    assert tuple(frames[1][47, 47]) == (128, 64, 0, 255)
    assert np.count_nonzero(frames[0][:, :, 0]) == 32 * 32


def test_cancelled_decode_cannot_restore_old_frames(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A decode finishing after cancellation leaves the idle item immediately expirable.

    Args:
        tmp_path: Isolated runtime directory.
        monkeypatch: Scoped replacements for the content registry and asset directory.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(current_print, "DIRECTORY", tmp_path)
    run = "f" * 32 + "-previous"
    directory = tmp_path / run
    directory.mkdir()
    Image.new("RGB", (64, 64), "green").save(directory / "thumbnail.png")
    entered = Event()
    release = Event()

    def slow_decode(
        path: Path,
        size: int,
        colour: tuple[int, int, int],
    ) -> tuple[tuple[GridView, ...], tuple[int, ...]]:
        """Hold a valid decoded asset until its owning run has ended.

        Args:
            path: Local preview asset.
            size: Selected percentage of the panel.
            colour: Desired model RGB colour.

        Returns:
            The decoded frames and their cumulative deadlines.
        """
        result = decode_frames(path, size, colour)
        entered.set()
        assert release.wait(3)
        return result

    monkeypatch.setattr(current_print, "decode_frames", slow_decode)
    preview = CurrentPrint()
    preview.attach(Mock(), Mock(), Mock())
    preview.receive({"run": run, "phase": "thumbnail", "expires": time() + 90})
    try:
        assert entered.wait(3)
        preview.receive({"run": "", "phase": "idle", "expires": 0})
    finally:
        release.set()

    assert preview._refresh is not None
    preview._refresh.join(timeout=3)
    with pytest.raises(StopIteration):
        next(iter(preview))
    assert preview.stop_reason is StopType.EXPIRED
    assert preview.get_content().shape == (64, 64, 4)


def test_rain_over_print_preserves_background_and_progress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Composite rain over model pixels, revealing the model when a drop moves.

    Args:
        monkeypatch: Isolate the content registry for this display.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    preview = CurrentPrint(priority=1)
    preview.pixels = np.full((64, 64, 4), (10, 20, 30, 255))
    rain = RainingGrid(priority=20)
    clock = Clock(priority=15)
    bar = PrintProgress(priority=30)
    bar.settings["enabled"].matrix = Mock()
    bar.update_progress(50)

    matrix = Mock(spec=Matrix, COMBINATION_OVERRIDES=Matrix.COMBINATION_OVERRIDES)
    assert Matrix._sort_content(matrix, bar, rain, preview, clock) == (
        preview,
        clock,
        rain,
        bar,
    )
    combo = Combination(content=(preview, rain, bar))
    rain.pixels[10, 10] = rain.pixels[-1, 0] = State.RAINDROP.state

    for layer in combo.content:
        combo._composite(layer)
    assert tuple(combo.pixels[10, 10]) == State.RAINDROP.color
    assert tuple(combo.pixels[10, 11]) == (10, 20, 30, 255)
    assert np.array_equal(combo.pixels[-1], bar.get_content()[0])

    rain.pixels[10, 10] = State.NULL.state
    for layer in combo.content:
        combo._composite(layer)
    assert tuple(combo.pixels[10, 10]) == (10, 20, 30, 255)
