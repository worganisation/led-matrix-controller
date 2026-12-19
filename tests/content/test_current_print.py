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
from content.current_print import CurrentPrint
from content.print_progress import PrintProgress
from content.raining_grid import State
from models.matrix import Matrix
from PIL import Image
from print_preview import bed
from print_preview.bed import AMBER, GREEN, POST, prepare_frames
from print_preview.protocol import ACTIVE_POLL
from print_preview.render import Projection, camera, motion
from print_preview.timeline import LOOKAHEAD, follow, toolpath

if TYPE_CHECKING:
    from pathlib import Path

    from numpy.typing import NDArray
    from print_preview.timeline import Timeline


def build_assets(directory: Path) -> None:
    """Write two overlapping stages and two orientations for playback tests.

    Args:
        directory: Temporary asset directory owned by one run.
    """
    directory.mkdir()
    stages = np.zeros(
        3,
        dtype=[
            ("offset", "u8"),
            ("shade", "u1", (64, 64)),
            ("view", "f4", 5),
        ],
    )
    stages["offset"] = [0, 20, 70]
    stages["view"] = Projection(40, 18, 4, 8, -10)
    stages["shade"][1:, 38:48, 16:48] = 171
    stages["shade"][2, 20:38, 16:32] = 171
    np.save(directory / "build.npy", stages)
    poses = np.array(
        [(20, 1.0, (-0.6, 0, 1)), (50, 4.0, (0.6, 0, 1)), (70, 7.0, (0.7, 0, 2))],
        dtype=[("offset", "u8"), ("seconds", "f8"), ("xyz", "f4", 3)],
    )
    np.save(directory / "motion.npy", poses)
    final = stages["shade"][2]
    np.save(directory / "turn.npy", np.stack([final, np.fliplr(final)]))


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
    build_assets(directory)
    preview._rgb("255,0,0")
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
        "phase": "ready",
        "position": 50,
        "size": 100,
        "expires": time() + 90,
        "completion": 85,
    })
    assert queued.wait(3)
    scheduler.request_content.assert_called_with({"id": bar.id, "priority": None})
    combo = Combination(content=(preview, clock), priority=4)
    frames = iter(combo)
    next(frames)
    clock_pixels = np.any(clock.get_content() != (0, 0, 0, 0), axis=-1)
    x, y = clock.position
    clock_area = combo.pixels[y : y + clock.height, x : x + clock.width]
    assert clock_pixels.any()
    assert np.array_equal(clock_area[clock_pixels], clock.get_content()[clock_pixels])
    assert tuple(combo.pixels[42, 24]) == (255, 0, 0, 255)
    assert np.count_nonzero(np.all(combo.pixels[60, :, :3] == AMBER, axis=1)) == 24

    preview._power("OFF")
    scheduler.request_content.assert_called_with({"id": bar.id, "priority": 4})
    assert np.count_nonzero(bar.get_content()[0, :, 0] == 101) == 54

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


def test_file_position_selects_only_deposited_geometry(tmp_path: Path) -> None:
    """Select the last completed extrusion and apply the filament tint and scale.

    Args:
        tmp_path: Isolated asset directory.
    """
    folder = tmp_path / "stages"
    build_assets(folder)
    colour = (255, 128, 0)
    empty, _ = prepare_frames(folder, 0, 100, colour, 100, finished=False, frame_rate=16)
    early, _ = prepare_frames(folder, 69, 100, colour, 100, finished=False, frame_rate=16)
    late, _ = prepare_frames(folder, 70, 100, colour, 100, finished=False, frame_rate=16)
    small, _ = prepare_frames(folder, 70, 100, colour, 50, finished=False, frame_rate=16)

    assert tuple(early[0][42, 22, :3]) == colour
    assert np.array_equal(early[0][26, 22], empty[0][26, 22])
    assert tuple(late[0][26, 22, :3]) == colour
    assert tuple(small[0][36, 28, :3]) == colour
    assert tuple(late[0][0, 0]) == (0, 0, 0, 0)
    assert tuple(small[0][0, 0]) == (0, 0, 0, 0)


def test_print_passes_in_front_of_only_the_left_upright() -> None:
    """Check both posts, the horizontal beams and the nozzle as the frame fades."""
    view = Projection(40, 18, 4, 8, -10)
    plate = bed.plate(view)
    pose = bed.project(view, (-0.65, 0.625, 2))
    model = Image.new("RGBA", (64, 64))
    empty = bed.scene(view, plate, model, pose, 1)

    model.paste((*current_print.MINT, 255), (15, 0, 59, 38))
    live = bed.scene(view, plate, model, pose, 1)
    fading = bed.scene(view, plate, model, pose, 1, fade=0.5)
    parked = bed.scene(view, plate, model, pose, 1, fade=1)

    left, right = pose.rail
    assert live.getpixel((left[0], 30)) == current_print.MINT
    for point in ((right[0], 30), (32, 8), (32, 32), left, right, pose.tip):
        assert live.getpixel(point) == empty.getpixel(point)
        assert parked.getpixel(point) == current_print.MINT

    assert fading == Image.blend(live, parked, 0.5)


def test_toolpath_follows_axes_at_constant_layer_height() -> None:
    """Trace a T without raising the rail until an actual layer change."""
    roads = np.array(
        [
            [-20, -10, 0.2, -20, 10, 0.2, 0.4, 0.2],
            [-20, 10, 0.2, 20, 10, 0.2, 0.4, 0.2],
            [20, 10, 0.2, 0, 10, 0.2, 0.4, 0.2],
            [0, 10, 0.2, 0, -10, 0.2, 0.4, 0.2],
            [0, -10, 5, 0, 10, 5, 0.4, 0.2],
        ],
        dtype=np.float32,
    )
    lens = camera(roads)
    times = np.column_stack((np.arange(5.0), np.arange(1.0, 6.0)))
    poses = motion(roads, np.array([10, 20, 30, 40, 50], dtype=np.uint64), times, lens)
    path = toolpath(poses, np.linspace(1, 4, 48))
    view = lens.view

    rails = {
        (view.point(-POST, 0, z + 6), view.point(POST, 0, z + 6)) for _, (_, _, z) in path
    }
    assert len(rails) == 1
    left, right = next(iter(rails))
    assert left[0] < right[0]
    assert left[1] < right[1]

    tips = {view.point(x, 0, z) for _, (x, _, z) in path}
    assert len(tips) > 10
    for _, (x, y, z) in path:
        tip = view.point(x, 0, z)
        deposit = view.point(x, y, z)
        assert abs(tip[0] - (deposit[0] - round(view.yx * y))) <= 1
        assert abs(tip[1] - (deposit[1] - round(view.yy * y))) <= 1

    raised = toolpath(poses, np.linspace(4, 5, 16))[-1][1]
    assert view.point(-POST, 0, raised[2] + 6)[1] < left[1]


def test_long_print_keeps_the_turn_between_infill_passes() -> None:
    """Follow a long pass at the correct file offset even in a dense print."""
    roads = np.tile(
        np.array(
            [
                [0, 0, 0.2, 40, 0, 0.2, 0.45, 0.2],
                [40, 0, 0.2, 40, 0.5, 0.2, 0.45, 0.2],
                [40, 0.5, 0.2, 0, 0.5, 0.2, 0.45, 0.2],
                [0, 0.5, 0.2, 0, 0, 0.2, 0.45, 0.2],
            ],
            dtype=np.float32,
        ),
        (18_000, 1),
    )
    offsets = np.arange(32, len(roads) * 32 + 1, 32, dtype=np.uint64)
    seconds = np.arange(len(roads) + 1, dtype=float)
    times = np.column_stack((seconds[:-1], seconds[1:]))
    poses = motion(roads, offsets, times, camera(roads))
    start, stop = int(offsets[-3]), int(offsets[-2])
    path = toolpath(poses, np.linspace(seconds[-3], seconds[-2], 60))

    assert path[0][0] == start
    assert path[-1][0] == stop
    assert path[0][1][0] > 0.9
    assert path[-1][1][0] < -0.9


def test_advance_and_reuse_across_delayed_reports(tmp_path: Path) -> None:
    """Keep one clock across late, early and missing progress confirmations.

    Args:
        tmp_path: Isolated runtime directory.
    """
    directory = tmp_path / "smooth"
    build_assets(directory)
    moves = np.load(directory / "motion.npy")
    path = np.tile(moves, 10)
    path["offset"] = np.arange(10, 310, 10)
    path["seconds"] = np.arange(1, 31)
    np.save(directory / "motion.npy", path)
    frames, first = prepare_frames(
        directory,
        10,
        10000,
        current_print.MINT,
        100,
        finished=False,
        frame_rate=60,
    )
    assert first is not None
    assert len(frames) == 60 * LOOKAHEAD + 1
    assert np.any(frames[0] != frames[first.index(1.5)])
    assert first.index(4) == 240
    assert first.index(60) == len(frames) - 1

    extended, second = prepare_frames(
        directory,
        40,
        10000,
        current_print.MINT,
        100,
        finished=False,
        frame_rate=60,
        previous=first,
        elapsed=4,
        cached=frames,
    )
    assert second is not None
    assert second.start == first.cursor(4)
    assert 0.95 <= second.speed < 1
    assert extended[0] is frames[240]
    assert extended[300] is frames[-1]
    assert len(extended) == len(frames)

    # The old clock keeps running for another 700 ms while the renderer works.
    now = 4.7
    started = second.aligned_start(first, now, now, 4)
    assert second.cursor(now - started) == pytest.approx(first.cursor(now))
    assert extended[second.index(now - started)] is frames[first.index(now)]

    third = follow(9, second, 2, 60, 30)
    assert third.start == second.cursor(2)
    assert second.speed < third.speed <= second.speed + 0.05


def test_frame_rate_applies_to_next_window(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep the ahead-of-time motion continuous across MQTT frame rate changes.

    Args:
        tmp_path: Temporary directory for the current print.
        monkeypatch: Local clock, content registry and preview directory.
    """
    now = 0.0
    monkeypatch.setattr(current_print, "monotonic", lambda: now)
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(current_print, "DIRECTORY", tmp_path)
    run = "b" * 32 + "-test"
    build_assets(tmp_path / run)
    preview = CurrentPrint()
    rate = preview.settings["frame_rate"]
    rate.matrix = Mock()
    lease = {"run": run, "phase": "ready", "size": 100, "expires": time() + 90}

    def advance(position: int) -> current_print.Playback:
        """Load a new window and wait for it to be ready.

        Args:
            position: The latest confirmed file offset.

        Returns:
            Playback for the window anchored at this report.
        """
        preview.receive({**lease, "position": position})
        assert preview._refresh is not None
        preview._refresh.join(timeout=3)
        assert preview._playback is not None

        return preview._playback

    rate.on_message(1)
    slow = advance(20)
    assert len(slow.frames) == 7
    now = 1.5
    assert slow.frame() is slow.frames[1]

    rate.on_message(60)
    assert preview._playback is slow
    assert slow.frame() is slow.frames[1]
    now = ACTIVE_POLL
    assert slow.frame() is slow.frames[3]

    fast = advance(50)
    assert len(fast.frames) == 60 * ACTIVE_POLL + 1
    assert 1 < len({id(frame) for frame in fast.frames}) < len(fast.frames)
    assert tuple(fast.frames[-1][26, 22, :3]) == current_print.MINT
    now += 1.5
    assert fast.frame() is fast.frames[90]
    now += 1.5
    assert fast.frame() is fast.frames[-1]

    preview.receive({"run": "", "phase": "idle", "expires": 0})


def test_switch_views_during_print(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spin the complete part and return to the latest deposit without requeueing.

    Args:
        tmp_path: Temporary directory for one job's shared assets.
        monkeypatch: Local clock, content registry and preview directory.
    """
    now = 0.0
    monkeypatch.setattr(current_print, "monotonic", lambda: now)
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(current_print, "DIRECTORY", tmp_path)
    run = "a" * 32 + "-model"
    build_assets(tmp_path / run)
    preview = CurrentPrint()
    queue = Mock()
    progress = Mock()
    preview.attach(Mock(), queue, progress)
    view = preview.settings["view"]
    view.matrix = Mock()
    lease = {"run": run, "phase": "ready", "size": 100, "expires": time() + 90}

    def display() -> NDArray[np.int_]:
        """Wait for the current view and sample a display tick.

        Returns:
            A copy of the compositable preview.
        """
        if refresh := preview._refresh:
            refresh.join(timeout=3)

        next(iter(preview))
        return preview.get_content().copy()

    preview.receive({**lease, "position": 20, "completion": 15})
    assert tuple(display()[60, 10, :3]) == AMBER

    view.on_message("spinning_model")
    first = display()
    progress.assert_called_with(15)
    assert tuple(first[10, 10, :3]) == current_print.MINT
    assert tuple(first[10, 53, :3]) == (0, 0, 0)
    rotation = preview._playback
    assert rotation is not None
    frames = rotation.frames

    now = 2.1
    advanced = {**lease, "position": 70, "completion": 65}
    preview.receive({**advanced, "paused": True})
    paused = display()
    assert tuple(paused[10, 53, :3]) == current_print.MINT
    assert preview._playback is rotation
    assert rotation.frames is frames
    progress.assert_called_with(65)
    now += 10
    assert np.array_equal(display(), paused)

    preview.receive(advanced)
    now += 2
    assert np.array_equal(display(), first)
    view.on_message("live_print_bed")
    bed_frame = display()
    assert tuple(bed_frame[26, 22, :3]) == current_print.MINT
    assert tuple(bed_frame[60, 30, :3]) == AMBER
    progress.assert_called_with(None)
    queue.assert_called_once_with(4)

    preview.receive({"run": "", "phase": "idle", "expires": 0})


def test_spinning_model_follows_the_verified_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep the chosen view through success and release it on an unready new job.

    Args:
        tmp_path: Temporary directory for one job's shared assets.
        monkeypatch: Local content registry and preview directory.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(current_print, "DIRECTORY", tmp_path)
    run = "b" * 32 + "-model"
    build_assets(tmp_path / run)
    preview = CurrentPrint(view=current_print.PrintView.SPINNING_MODEL, size=50)
    preview._rgb("255,0,0")
    queue = Mock()
    progress = Mock()
    preview.attach(Mock(), queue, progress)
    lease = {"run": run, "phase": "ready", "size": 100, "expires": time() + 90}
    preview.receive({**lease, "position": 90, "completion": 88})
    if refresh := preview._refresh:
        refresh.join(timeout=3)

    playback = preview._playback
    assert playback is not None
    assert tuple(playback.frames[0][21, 21]) == (255, 0, 0, 255)
    assert tuple(playback.frames[0][21, 42]) == (0, 0, 0, 0)
    assert tuple(playback.frames[0][10, 10]) == (0, 0, 0, 0)

    preview.receive({**lease, "phase": "finished", "position": 100})
    if refresh := preview._refresh:
        refresh.join(timeout=3)

    assert preview._playback is playback
    progress.assert_called_with(None)
    preview.receive({**lease, "run": "c" * 32 + "-other", "phase": "thumbnail"})
    queue.assert_called_with(None)
    with pytest.raises(StopIteration):
        next(iter(preview))

    preview.receive({"run": "", "phase": "idle", "expires": 0})


def test_resuming_uses_the_rendered_strip_width(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Replace the pre-pause strip while preserving the frozen carriage position.

    Args:
        tmp_path: Isolated directory for the active print.
        monkeypatch: Scoped clock, content registry and preview path.
    """
    now = 0.0
    monkeypatch.setattr(current_print, "monotonic", lambda: now)
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(current_print, "DIRECTORY", tmp_path)
    run = "e" * 32 + "-pause"
    build_assets(tmp_path / run)
    preview = CurrentPrint()
    lease = {"run": run, "phase": "ready", "size": 100, "expires": time() + 90}
    preview.receive({**lease, "position": 20})
    if worker := preview._refresh:
        worker.join(timeout=3)

    now = 1.0
    preview.receive({**lease, "position": 50, "paused": True})
    next(iter(preview))
    paused = preview.get_content().copy()
    assert np.count_nonzero(np.all(paused[60, :, :3] == AMBER, axis=1)) == 10

    now += 15
    preview.receive({**lease, "position": 50})
    if worker := preview._refresh:
        worker.join(timeout=3)

    next(iter(preview))
    resumed = preview.get_content().copy()
    assert np.count_nonzero(np.all(resumed[60, :, :3] == AMBER, axis=1)) == 24
    assert np.array_equal(paused[:60], resumed[:60])

    now += 1
    next(iter(preview))
    assert np.any(resumed[:60] != preview.get_content()[:60])
    preview.receive({"run": "", "phase": "idle", "expires": 0})


def test_pause_interrupt_resume_and_park(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Freeze the carriage and pick up new deposits when a notification ends.

    Args:
        tmp_path: Isolated runtime directory.
        monkeypatch: Local clock, content registry and run assets.
    """
    now = 0.0
    monkeypatch.setattr(current_print, "monotonic", lambda: now)
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(current_print, "DIRECTORY", tmp_path)
    run = "c" * 32 + "-test"
    build_assets(tmp_path / run)
    preview = CurrentPrint()
    queue = Mock()
    preview.attach(Mock(), queue, Mock())
    lease = {
        "run": run,
        "phase": "ready",
        "size": 100,
        "position": 50,
        "expires": time() + 90,
    }

    def display() -> NDArray[np.int_]:
        """Wait for the off-thread load and read a panel tick.

        Returns:
            A copy of the frame presented to the compositor.
        """
        if preview._refresh:
            preview._refresh.join(timeout=3)

        next(iter(preview))
        return preview.get_content().copy()

    preview.receive(lease)
    initial = display()
    now += 0.6
    preview.receive({**lease, "paused": True})
    paused = display()
    assert np.any(initial != paused)
    now = 14
    assert np.array_equal(display(), paused)

    preview.stop(StopType.PRIORITY, reset_priority=False)
    preview.receive({**lease, "position": 100})
    display()
    now += 3
    resumed = display()
    now += 2
    assert np.array_equal(resumed, display())
    assert tuple(resumed[26, 22, :3]) == current_print.MINT
    assert tuple(resumed[60, 55, :3]) == AMBER
    queue.assert_called_once_with(4)

    preview.receive({**lease, "phase": "finished", "position": 100})
    assert tuple(display()[60, 55, :3]) == GREEN
    now += 1
    first = display()
    now += 0.15
    second = display()
    assert tuple(first[26, 22, :3]) == current_print.MINT
    assert tuple(second[26, 42, :3]) == current_print.MINT
    assert tuple(second[60, 55, :3]) == GREEN

    preview.receive({**lease, "run": "d" * 32 + "-other", "phase": "idle"})
    queue.assert_called_with(None)
    with pytest.raises(StopIteration):
        next(iter(preview))

    preview.receive({"run": "", "phase": "idle", "expires": 0})


def test_slow_window_advances_then_catches_up(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep moving when progress reports arrive faster than the renderer.

    Args:
        tmp_path: Isolated preview directory.
        monkeypatch: Local content registry, clock, runtime path and rendering delay.
    """
    now = 0.0
    monkeypatch.setattr(current_print, "monotonic", lambda: now)
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(current_print, "DIRECTORY", tmp_path)
    run = "d" * 32 + "-slow"
    build_assets(tmp_path / run)
    preview = CurrentPrint(frame_rate=60)
    lease = {"run": run, "phase": "ready", "size": 100, "expires": time() + 90}
    preview.receive({**lease, "position": 20})
    assert preview._refresh is not None
    preview._refresh.join(timeout=3)
    initial = preview._playback
    assert initial is not None

    entered, release, catch_up = Event(), Event(), Event()
    fit = bed.fit

    def delayed_fit(image: Image.Image, size: int) -> NDArray[np.uint8]:
        """Hold the window until two more position reports have arrived.

        Args:
            image: Composed scene.
            size: Display scale percentage.

        Returns:
            The scaled panel pixels.
        """
        entered.set()
        gate = release if preview._playback is initial else catch_up
        assert gate.wait(3)
        return fit(image, size)

    monkeypatch.setattr(bed, "fit", delayed_fit)
    now = 3.0
    preview.receive({**lease, "position": 50})
    first = preview._refresh
    try:
        assert entered.wait(3)
        now += 1
        preview.receive({**lease, "position": 60})
        preview.receive({**lease, "position": 70})
    finally:
        release.set()

    first.join(timeout=3)
    try:
        assert (moving := preview._playback) is not None
        assert moving is not initial
        assert len(moving.frames) == 60 * ACTIVE_POLL + 1
        assert moving.frame() is moving.frames[60]
        assert np.any(moving.frames[0] != moving.frames[-1])
        latest = preview._refresh
        assert latest is not None
    finally:
        catch_up.set()

    latest.join(timeout=3)
    assert (complete := preview._playback) is not None
    assert tuple(complete.frames[-1][26, 22, :3]) == current_print.MINT
    assert tuple(complete.frames[-1][60, 41, :3]) == AMBER
    preview.receive({"run": "", "phase": "idle", "expires": 0})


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
    build_assets(directory)
    entered = Event()
    release = Event()

    def slow_decode(
        path: Path,
        position: int,
        file_size: int,
        colour: tuple[int, int, int],
        size: int,
        *,
        finished: bool,
        frame_rate: int,
        previous: Timeline | None,
        elapsed: float,
        cached: tuple[NDArray[np.uint8], ...],
    ) -> tuple[tuple[NDArray[np.uint8], ...], Timeline | None]:
        """Hold a valid decoded asset until its owning run has ended.

        Args:
            path: Run's preview directory.
            position: Confirmed file offset.
            file_size: Current job length.
            colour: Desired model RGB colour.
            size: Selected percentage of the panel.
            finished: Whether to park and turn the finished print.
            frame_rate: Requested number of frames per second during printing.
            previous: Playback clock for this run.
            elapsed: Seconds since that window began.
            cached: Reusable panel pixels.

        Returns:
            Frames awaiting publication.
        """
        result = prepare_frames(
            path,
            position,
            file_size,
            colour,
            size,
            finished=finished,
            frame_rate=frame_rate,
            previous=previous,
            elapsed=elapsed,
            cached=cached,
        )
        entered.set()
        assert release.wait(3)
        return result

    monkeypatch.setattr(current_print, "prepare_frames", slow_decode)
    preview = CurrentPrint()
    preview.attach(Mock(), Mock(), Mock())
    preview.receive({
        "run": run,
        "phase": "ready",
        "position": 50,
        "size": 100,
        "expires": time() + 90,
    })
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
