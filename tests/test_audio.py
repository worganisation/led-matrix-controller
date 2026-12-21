"""Audio frame transport, spectrum mapping and worker regression tests."""

from __future__ import annotations

import fcntl
import importlib
import sys
import threading
import time
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

import numpy as np
import pytest
from content import Clock, Combination, GifViewer, RainingGrid
from content.audio_motion import AudioMotion
from content.audio_scenes import render_scene
from content.audio_scenes.dancers import load_dance_sheet
from content.audio_scenes.london import load_traffic_sprites
from content.audio_scenes.rave.looks import Rave
from content.audio_visualiser import AudioVisualiser
from content.base import StopType
from content.bass_jelly import bass_jelly
from content.current_print import CurrentPrint
from content.print_progress import PrintProgress
from content.raining_grid import State
from content.setting import ParameterSetting
from main import main
from models.matrix import Matrix
from paho.mqtt.client import MQTTMessage
from scipy.fft import rfftfreq
from utils import const, helpers
from utils.helpers import AudioStyle
from utils.mqtt import MqttClient

if TYPE_CHECKING:
    from collections.abc import Iterator
    from types import ModuleType

    from numpy.typing import NDArray


@pytest.fixture
def processor_module(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Replace unavailable audio hardware at its module boundary."""
    monkeypatch.setitem(sys.modules, "pyaudio", Mock())
    sys.modules.pop("audio_processor", None)
    module = importlib.import_module("audio_processor")
    monkeypatch.setattr(module, "MqttClient", Mock())
    return module


@pytest.fixture
def frames(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[helpers.AudioFrameBuffer]:
    """Use an isolated shared frame file."""
    monkeypatch.setattr(helpers, "_AUDIO_FRAME_DIRECTORY", tmp_path)
    frame = helpers.AudioFrameBuffer()
    yield frame
    frame.close()


def test_maximum_chunk_and_reopen(frames: helpers.AudioFrameBuffer) -> None:
    """The maximum configured chunk fits and survives another reader closing."""
    magnitudes = np.linspace(0, 1, 10001)
    frames.write(magnitudes, 20000, 44100)
    second = helpers.AudioFrameBuffer(reader=True)
    snapshot = np.zeros_like(magnitudes)
    assert second.read(snapshot, 20000, 44100)
    np.testing.assert_array_equal(snapshot, magnitudes)
    second.close()
    assert frames.read(snapshot, 20000, 44100)
    assert not frames.read(snapshot, 20000, 48000)
    assert not frames.read(snapshot[:221], 441, 44100)


def test_busy_frame_does_not_block(frames: helpers.AudioFrameBuffer) -> None:
    """A renderer skips frames while another file descriptor owns the writer lock."""
    second = helpers.AudioFrameBuffer()
    fcntl.flock(second._fd, fcntl.LOCK_EX)
    try:
        assert not frames.read(np.zeros(221), 441, 44100)
    finally:
        fcntl.flock(second._fd, fcntl.LOCK_UN)
        second.close()


def test_stale_frame_is_rejected(
    frames: helpers.AudioFrameBuffer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An exited producer does not leave a permanently lit spectrum."""
    frames.write(np.ones(221), 441, 44100)
    now = time.monotonic()
    monkeypatch.setattr("utils.helpers.time.monotonic", lambda: now + 2)
    assert not frames.read(np.zeros(221), 441, 44100)


def test_fft_frequency_mapping_and_coincident_foci() -> None:
    """The selected bin is at the cutoff, with finite coincident-foci indices."""
    visualiser = AudioVisualiser(chunk_size=441, sample_rate=44100)
    frequencies = rfftfreq(441, 1 / 44100)
    assert frequencies[visualiser.freq_bin_indices.max()] <= 5000
    assert frequencies[visualiser.freq_bin_indices.max()] > 4800
    visualiser.high_freq_x = visualiser.low_freq_x
    visualiser.high_freq_y = visualiser.low_freq_y
    with np.errstate(divide="raise", invalid="raise"):
        visualiser.update_frequency_foci()
    assert visualiser.freq_bin_indices.min() >= 0


def test_silence_and_transients_remain_finite(processor_module: ModuleType) -> None:
    """A full silence history cannot create NaN frames or overflow the colormap."""
    processor = processor_module.AudioProcessor()
    for _ in range(processor_module.SETTINGS.magnitude_history_size):
        with np.errstate(divide="raise", invalid="raise"):
            result = processor.normalise_magnitudes(np.zeros(441, dtype=np.int16))
        assert not result.any()
    result = processor.normalise_magnitudes(np.full(441, 32767, dtype=np.int16))
    assert np.isfinite(result).all()
    assert result.max() <= 1


def test_callbacks_only_change_desired_state(processor_module: ModuleType) -> None:
    """MQTT callbacks validate configuration without touching the native stream."""
    processor = processor_module.AudioProcessor()
    processor._on_chunk_size_message(20000)
    processor._on_sample_rate_message(48000)
    processor._on_chunk_size_message(20001)
    processor._on_sample_rate_message(value=True)
    assert (processor.chunk_size, processor.sample_rate) == (20000, 48000)
    processor._on_current_content_message("audio-visualiser")
    assert processor.active
    processor._on_current_content_message("clock")
    assert not processor.active
    processor_module.pyaudio.PyAudio.assert_not_called()


def test_worker_stops_without_waiting_for_full_chunk(
    processor_module: ModuleType,
    frames: helpers.AudioFrameBuffer,
) -> None:
    """Even a very slow sampling rate does not make shutdown wait for samples."""
    del frames
    stream: Mock = processor_module.pyaudio.PyAudio.return_value.open.return_value
    stream.get_read_available.return_value = 0
    processor = processor_module.AudioProcessor()
    processor._on_chunk_size_message(20000)
    processor._on_sample_rate_message(1)
    processor._on_current_content_message("audio-visualiser")
    opened = threading.Event()

    def no_samples() -> int:
        opened.set()
        return 0

    stream.get_read_available.side_effect = no_samples
    processor.start()
    assert opened.wait(1)
    processor.close()
    assert not processor.worker_thread.is_alive()
    stream.read.assert_not_called()
    stream.close.assert_called_once()


def test_worker_reconfigures_on_its_own_thread(
    processor_module: ModuleType,
    frames: helpers.AudioFrameBuffer,
) -> None:
    """A retained setting update cannot close a stream from the MQTT thread."""
    del frames
    processor = processor_module.AudioProcessor()
    stream: Mock = processor_module.pyaudio.PyAudio.return_value.open.return_value
    first_poll = threading.Event()
    reconfigured = threading.Event()
    owner_threads: list[int] = []

    def available() -> int:
        first_poll.set()
        return 0

    def open_stream(**kwargs: object) -> Mock:
        owner_threads.append(threading.get_ident())
        if kwargs["frames_per_buffer"] == 1000:
            reconfigured.set()
        return stream

    processor_module.pyaudio.PyAudio.return_value.open.side_effect = open_stream
    stream.get_read_available.side_effect = available
    processor._on_current_content_message("audio-visualiser")
    processor.start()
    try:
        assert first_poll.wait(1)
        processor._on_chunk_size_message(1000)
        assert reconfigured.wait(1)
    finally:
        processor.close()

    assert len(owner_threads) == 2
    assert len(set(owner_threads)) == 1
    assert owner_threads[0] != threading.get_ident()
    assert stream.close.call_count == 2


def test_refresh_capture_devices(
    processor_module: ModuleType,
    frames: helpers.AudioFrameBuffer,
) -> None:
    """Recover a missing input without restarting the MQTT worker.

    Args:
        processor_module: Processor with mocked PortAudio and MQTT.
        frames: Isolated frame storage.
    """
    del frames
    processor = processor_module.AudioProcessor()
    processor._on_current_content_message("audio-visualiser")
    processor_module.pyaudio.paInvalidDevice = -9996
    unavailable = Mock()
    unavailable.open.side_effect = OSError(-9996, "Invalid input device")
    ready = Mock()
    processor_module.pyaudio.PyAudio.side_effect = [unavailable, ready]
    stream = ready.open.return_value

    def finish_read() -> int:
        """Stop capture once the replacement stream is polled.

        Returns:
            The number of samples currently available.
        """
        processor._shutdown.set()
        return 0

    stream.get_read_available.side_effect = finish_read
    processor._run_stream()

    unavailable.terminate.assert_called_once()
    stream.close.assert_called_once()
    ready.terminate.assert_called_once()


def test_worker_failure_requests_service_restart(
    processor_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dead audio worker cannot leave the MQTT process silently healthy."""
    processor = processor_module.AudioProcessor()
    monkeypatch.setattr(
        processor,
        "_run_stream",
        Mock(side_effect=OSError("driver failed")),
    )
    terminate = Mock()
    monkeypatch.setattr(processor_module.os, "kill", terminate)
    processor.process_incoming_audio()
    terminate.assert_called_once_with(
        processor_module.os.getpid(),
        processor_module.signal.SIGTERM,
    )


def test_invalid_frame_shape_cannot_overwrite_transport(
    frames: helpers.AudioFrameBuffer,
) -> None:
    """Malformed producer buffers are rejected before copying into the mapping."""
    with pytest.raises(ValueError, match="length"):
        frames.write(np.zeros(220), 441, 44100)
    with pytest.raises(ValueError, match="capacity"):
        frames.write(np.zeros(10002), 20002, 44100)


def test_interrupted_write_invalidates_frame(
    frames: helpers.AudioFrameBuffer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A producer failure during the copy cannot expose a partially written frame."""
    frames.write(np.ones(221), 441, 44100)
    with monkeypatch.context() as patch:
        patch.setattr(
            "utils.helpers.np.copyto",
            Mock(side_effect=OSError("copy interrupted")),
        )
        with pytest.raises(OSError, match="interrupted"):
            frames.write(np.zeros(221), 441, 44100)
    assert not frames.read(np.zeros(221), 441, 44100)


def test_plain_text_current_content_dispatch(
    processor_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Dispatch the actual matrix wire format through the real MQTT wrapper."""
    wrapper = object.__new__(MqttClient)
    wrapper._client = Mock()
    wrapper._topics = {}
    monkeypatch.setattr(processor_module, "MqttClient", lambda **_: wrapper)
    processor = processor_module.AudioProcessor()
    callbacks = {
        call.args[0]: call.args[1]
        for call in wrapper._client.message_callback_add.call_args_list
    }

    def dispatch(topic: str, payload: bytes) -> None:
        message = MQTTMessage(topic=topic.encode())
        message.payload = payload
        callbacks[topic](wrapper._client, None, message)

    dispatch(processor_module.CURRENT_CONTENT_TOPIC, b"audio-visualiser")
    assert processor.active
    dispatch(processor_module.CURRENT_CONTENT_TOPIC, b"combination")
    assert not processor.active
    dispatch(processor_module.COMBO_CONTENT_TOPIC, b'["audio-visualiser", "clock"]')
    assert processor.active
    dispatch(processor_module.CURRENT_CONTENT_TOPIC, b"")
    assert processor.current_content is None
    assert not processor.active
    assert processor_module.CURRENT_CONTENT_TOPIC in wrapper._topics


def _tone(hz: int, hops: int, rate: int = 44100) -> NDArray[np.int16]:
    """Produce a phase-continuous PCM tone in 10 ms chunks.

    Args:
        hz: Frequency in Hz, or zero for silence.
        hops: Number of chunks.
        rate: Samples per second.

    Returns:
        One row of mono samples per capture read.
    """
    samples = np.arange(hops * (rate // 100))
    wave = np.sin(2 * np.pi * hz * samples / rate)
    pcm: NDArray[np.int16] = (12000 * wave).astype(np.int16)
    return pcm.reshape(hops, -1)


def test_peak_telemetry_matches_spectrum_gain(processor_module: ModuleType) -> None:
    """Scale a quieter repeat against the reported peak.

    Args:
        processor_module: Audio processor with disconnected hardware and MQTT.
    """
    processor = processor_module.AudioProcessor()
    tone = _tone(1000, 1)[0]
    processor.normalise_magnitudes(tone)
    peak = processor.mqtt.publish.call_args.args[1]

    quieter = processor.normalise_magnitudes(tone // 2)
    assert peak == pytest.approx(np.abs(np.fft.rfft(tone))[10])
    assert quieter[10] == pytest.approx(0.5, abs=0.001)


def test_jelly_kick_sustain_and_release(processor_module: ModuleType) -> None:
    """A low note propels the bell once, then glows and fades back to drift.

    Args:
        processor_module: Audio processor with disconnected hardware and MQTT.
    """
    processor = processor_module.AudioProcessor()
    processor._configure_fft(AudioStyle.BASS_JELLY, 441, 44100)
    motion = AudioMotion()
    bin_hz = 44100 / processor.fft_size
    bass = _tone(75, 100)

    for samples in _tone(0, 200):
        motion.advance(processor.normalise_magnitudes(samples), bin_hz, 0.01)

    assert motion.bass == motion.kick == 0
    for samples in bass[:3]:
        motion.advance(processor.normalise_magnitudes(samples), bin_hz, 0.01)

    assert motion.kick > 0.8
    initial_lift = motion.lift
    contracted = bass_jelly(motion)
    for samples in bass[3:12]:
        motion.advance(processor.normalise_magnitudes(samples), bin_hz, 0.01)

    assert motion.lift > initial_lift
    for samples in bass[12:]:
        spectrum = processor.normalise_magnitudes(samples)
        motion.advance(spectrum, bin_hz, 0.01)

    assert spectrum.argmax() * bin_hz == 75
    assert motion.kick < 0.01
    assert motion.bass > 0.9
    expanded = bass_jelly(motion)
    assert expanded.shape == (64, 64, 4)
    assert expanded[:, :, 0].sum() > contracted[:, :, 0].sum()

    for samples in _tone(0, 150):
        motion.advance(processor.normalise_magnitudes(samples), bin_hz, 0.01)

    assert motion.bass < 0.01
    still = bass_jelly(motion)
    motion.advance(np.zeros_like(spectrum), bin_hz, 0.25)
    assert np.any(bass_jelly(motion) != still)


@pytest.mark.parametrize("hz", [700, 7000])
def test_jelly_upper_bands(processor_module: ModuleType, hz: int) -> None:
    """Distinguish flowing strands and sparse sparkles at a different input rate.

    Args:
        processor_module: Audio processor with disconnected hardware and MQTT.
        hz: Midrange or treble tone frequency.
    """
    processor = processor_module.AudioProcessor()
    processor._configure_fft(AudioStyle.BASS_JELLY, 480, 48000)
    motion = AudioMotion()
    bin_hz = 48000 / processor.fft_size
    for samples in _tone(hz, 100, 48000):
        motion.advance(processor.normalise_magnitudes(samples), bin_hz, 0.01)

    assert motion.bass < 0.01
    if hz == 700:
        assert motion.mids > 0.9
        assert motion.flow > 1.8 * motion.elapsed
    else:
        assert motion.treble > 0.9
        lit = bass_jelly(motion)
        motion.treble = 0
        assert 0 < np.any(lit != bass_jelly(motion), axis=-1).sum() <= 11


@pytest.mark.parametrize("style", [style for style in AudioStyle if style.windowed])
def test_scene_responds_to_kick(processor_module: ModuleType, style: AudioStyle) -> None:
    """Compare each scene with and without a bass burst at the same animation time.

    Args:
        processor_module: Capture pipeline with disconnected hardware and MQTT.
        style: Animated style to exercise.
    """
    processor = processor_module.AudioProcessor()
    processor._configure_fft(style, 441, 44100)
    motion = AudioMotion()
    for samples in np.vstack((_tone(75, 5), _tone(0, 5))):
        motion.advance(
            processor.normalise_magnitudes(samples),
            44100 / processor.fft_size,
            0.01,
        )

    active = render_scene(style, motion, Rave())
    idle = render_scene(
        style,
        AudioMotion(elapsed=motion.elapsed, flow=motion.flow),
        Rave(),
    )
    assert active.shape == (64, 64, 4)
    assert 0 <= active.min() <= active.max() <= 255
    assert np.all(active[:, :, 3] == 255)
    assert np.count_nonzero(np.any(active != idle, axis=-1)) > 50


def test_godzilla_breath_crosses_the_skyline_on_sustained_bass(
    processor_module: ModuleType,
) -> None:
    """Check that a held bass note lights the space between the monsters, then fades.

    Args:
        processor_module: Capture pipeline with disconnected hardware and MQTT.
    """
    style = AudioStyle.GODZILLA_VS_KONG
    processor = processor_module.AudioProcessor()
    processor._configure_fft(style, 441, 44100)
    motion = AudioMotion()

    for samples in _tone(75, 80):
        motion.advance(processor.normalise_magnitudes(samples), 25, 0.01)

    lit = render_scene(style, motion, Rave())
    for samples in _tone(0, 120):
        motion.advance(processor.normalise_magnitudes(samples), 25, 0.01)

    idle = render_scene(style, motion, Rave())
    assert motion.beat == 1
    assert lit[23:36, 26:34, 2].mean() > idle[23:36, 26:34, 2].mean() + 40


def test_dance_steps_follow_attacks(processor_module: ModuleType) -> None:
    """Step once for a sustained note and reverse on the next kick.

    Args:
        processor_module: Capture pipeline with disconnected hardware and MQTT.
    """
    processor = processor_module.AudioProcessor()
    processor._configure_fft(AudioStyle.DANCING_PENGUINS, 441, 44100)
    motion = AudioMotion()
    for samples in _tone(75, 10):
        motion.advance(processor.normalise_magnitudes(samples), 25, 0.01)

    assert motion.swing > 0.8
    for samples in np.vstack((_tone(75, 50), _tone(0, 70))):
        motion.advance(processor.normalise_magnitudes(samples), 25, 0.01)

    assert motion.beat == 1
    assert abs(motion.swing) < 0.01
    for samples in _tone(75, 10):
        motion.advance(processor.normalise_magnitudes(samples), 25, 0.01)

    assert motion.beat == 2
    assert motion.swing < -0.8


@pytest.mark.parametrize("style", [AudioStyle.DANCING_ALIENS, AudioStyle.LONDON_DRIVE])
def test_scene_artwork_survives_privilege_drop(
    monkeypatch: pytest.MonkeyPatch,
    style: AudioStyle,
) -> None:
    """Render the first special move or passing vehicle after losing file access.

    Args:
        monkeypatch: Isolate the content registry for a fresh controller.
        style: Scene whose sprites must be ready before the matrix starts.
    """
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    motion = AudioMotion(beat=5, elapsed=1.2, _last_beat=1, flow=1.7, lift=0.45)
    expected = render_scene(style, motion, Rave(), alien_grooviness=96)

    load_dance_sheet.cache_clear()
    load_traffic_sprites.cache_clear()
    visualiser = AudioVisualiser()

    with patch("PIL.Image.open", side_effect=PermissionError):
        frame = render_scene(style, motion, visualiser._rave, alien_grooviness=96)

    np.testing.assert_array_equal(frame, expected)


def test_alien_grooviness_changes_live_steps(
    frames: helpers.AudioFrameBuffer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Turn up the dance during playback and check both partners jump and land.

    Args:
        frames: Isolated audio transport for the bass pulses.
        monkeypatch: Isolate the content registry and control the playback clock.
    """
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    clock = Mock()
    clock.monotonic.return_value = 100.0
    monkeypatch.setattr("content.audio_visualiser.monotonic", clock.monotonic)
    monkeypatch.setattr(helpers, "time", clock)

    visualiser = AudioVisualiser(style=AudioStyle.DANCING_ALIENS)
    control = visualiser.settings["alien_grooviness"]
    control.matrix = Mock()

    silence = np.zeros(883)
    kick = silence.copy()
    kick[3] = 1

    with closing(iter(visualiser)) as animation:
        next(animation)
        shoulders = []
        for level in (0, 50, 100):
            control.on_message(level)
            for _ in range(4):
                clock.monotonic.return_value += 0.4
                frames.write(silence, 1764, 44100)
                next(animation)

                clock.monotonic.return_value += 0.06
                frames.write(kick, 1764, 44100)
                next(animation)

            pixels = visualiser.get_content()[:, :, :3]
            collars = np.all(pixels == (255, 234, 88), axis=-1)
            shoulders.append(np.nonzero(collars)[0].min())

        assert shoulders[0] > shoulders[1] > shoulders[2]
        assert visualiser._motion.beat == 12

        clock.monotonic.return_value += 1
        frames.write(silence, 1764, 44100)
        next(animation)
        landed = visualiser.get_content()[:, :, :3]

        for colour in ((147, 250, 69), (255, 131, 222)):
            airborne = np.nonzero(np.all(pixels == colour, axis=-1))[0]
            grounded = np.nonzero(np.all(landed == colour, axis=-1))[0]
            assert grounded.max() - airborne.max() >= 6


def test_style_switch_on_running_stream(
    processor_module: ModuleType,
    frames: helpers.AudioFrameBuffer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Switch both ends of a real buffer between transforms on the same stream.

    Args:
        processor_module: Audio processor with disconnected hardware and MQTT.
        frames: Isolated shared memory for the worker and renderer.
        monkeypatch: Isolate the content registry.
    """
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    visualiser = AudioVisualiser()
    style = visualiser.settings["style"]
    style.matrix = Mock()
    processor = processor_module.AudioProcessor()
    processor._on_current_content_message(visualiser.id)
    callbacks = {
        call.args[0]: call.args[1]
        for call in processor.mqtt.add_topic_callback.call_args_list
    }
    select_window = callbacks[style.mqtt_topic]
    stream = processor_module.pyaudio.PyAudio.return_value.open.return_value
    tone = _tone(1000, 1).tobytes()
    stream.read.side_effect = [
        tone,
        *(chunk.tobytes() for chunk in _tone(75, 4)),
        _tone(0, 1).tobytes(),
        tone,
    ]

    def available() -> Iterator[int]:
        """Interleave commands and rendering with complete capture reads.

        Yields:
            Available samples for each poll on the worker thread.
        """
        yield 441
        next(animation)
        spectrum = visualiser.get_content()
        assert np.all(spectrum[visualiser.freq_bin_indices == 10] == (255, 0, 0, 255))

        style.on_message("bass_jelly")
        select_window("bass_jelly")
        # A command during an empty poll takes effect on the next capture iteration.
        yield 0
        yield from (441,) * 4
        next(animation)
        assert visualiser._motion.kick > 0.8
        jelly = visualiser.get_content()
        assert np.all(jelly[:, :, 3] == 255)

        style.on_message("dancing_penguins")
        select_window("dancing_penguins")
        yield 0
        yield 441
        next(animation)
        overlap = np.zeros(883)
        assert frames.read(overlap, 1764, 44100)
        assert overlap[3] > 0.5
        assert np.any(visualiser.get_content() != jelly)

        style.on_message("spectrum")
        select_window("spectrum")
        yield 0
        yield 441
        next(animation)
        np.testing.assert_array_equal(visualiser.get_content(), spectrum)
        assert frames.read(np.zeros(221), 441, 44100)
        processor._shutdown.set()
        yield 0

    with closing(iter(visualiser)) as animation:
        stream.get_read_available.side_effect = available()
        processor._run_stream()

    processor_module.pyaudio.PyAudio.return_value.open.assert_called_once()


def test_missed_read_holds_briefly_then_expires(
    frames: helpers.AudioFrameBuffer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Hold the spectrum across a busy read and clear it if capture stalls.

    Args:
        frames: Isolated shared memory with an independently lockable writer.
        monkeypatch: Isolate the registry and supply a deterministic clock.
    """
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    clock = Mock()
    clock.monotonic.return_value = 100
    monkeypatch.setattr(helpers, "time", clock)
    monkeypatch.setattr("content.audio_visualiser.monotonic", clock.monotonic)
    visualiser = AudioVisualiser()
    frames.write(np.ones(221), 441, 44100)

    with closing(iter(visualiser)) as animation:
        next(animation)
        lit = visualiser.get_content()
        assert lit.any()

        fcntl.flock(frames._fd, fcntl.LOCK_EX)
        try:
            clock.monotonic.return_value += 0.01
            next(animation)
            np.testing.assert_array_equal(visualiser.get_content(), lit)
        finally:
            fcntl.flock(frames._fd, fcntl.LOCK_UN)

        clock.monotonic.return_value += 0.1
        next(animation)
        assert not visualiser.get_content().any()


@pytest.mark.parametrize(
    ("style", "rain_first"),
    [(AudioStyle.SPECTRUM, False), (AudioStyle.RAVE, True)],
)
def test_rain_over_audio(
    frames: helpers.AudioFrameBuffer,
    monkeypatch: pytest.MonkeyPatch,
    mqtt_client: MqttClient,
    style: AudioStyle,
    rain_first: bool,
) -> None:
    """Compose rain over audio in either queue order using the controller's scheduler.

    Args:
        frames: Isolated audio transport.
        monkeypatch: Disconnect the hardware and advance the controller manually.
        mqtt_client: Disconnected broker client.
        style: Audio background to render.
        rain_first: Put rain first in the equal-priority queue.
    """
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    monkeypatch.setattr(
        "models.matrix.mtrx.RGBMatrix",
        Mock(return_value=Mock(width=64, height=64)),
    )
    monkeypatch.setattr(Matrix, "_start_content_thread", Mock())
    monkeypatch.setattr(ParameterSetting, "_MQTT_CLIENT", mqtt_client, raising=False)
    monkeypatch.setattr("main.MqttClient", Mock(return_value=mqtt_client))
    monkeypatch.setattr("main.display_tracer", Mock(return_value=None))
    audio_time = Mock()
    audio_time.monotonic.return_value = 100.0
    monkeypatch.setattr(helpers, "time", audio_time)
    monkeypatch.setattr("content.audio_visualiser.monotonic", audio_time.monotonic)

    audio = AudioVisualiser(style=style)
    rain = RainingGrid(plants_enabled=False)
    rain.pixels[8, 4] = State.RAINDROP.state
    clock, combination = Clock(), Combination()
    library = (audio, rain, clock, combination, CurrentPrint(), PrintProgress())
    monkeypatch.setattr("main.get_library", Mock(return_value=library))
    main()
    matrix = audio.settings["style"].matrix

    for item in (rain, audio) if rain_first else (audio, rain):
        matrix.request_content({"id": item.id, "priority": 10})

    matrix.current_content = matrix._get_next_content()[0]
    assert matrix.current_content is combination
    assert list(combination.content_ids) == [audio.id, rain.id]

    fft_size = style.fft_size(audio.chunk_size, audio.sample_rate)
    frames.write(np.full(fft_size // 2 + 1, 0.5), fft_size, audio.sample_rate)
    with closing(iter(combination)) as animation:
        next(animation)
        expected = audio.get_content().copy()
        assert expected[:, :, :3].any()
        drops = rain.get_content()
        mask = drops[:, :, 3] > 0
        assert mask[9, 4]
        expected[mask] = drops[mask]
        np.testing.assert_array_equal(combination.get_content(), expected)

        matrix.request_content({"id": clock.id, "priority": 15})
        next(animation)
        assert list(combination.content_ids) == [audio.id, clock.id, rain.id]
        assert clock.active

        matrix.request_content({"id": rain.id, "priority": None})
        for _ in range(const.TICKS_PER_SECOND):
            next(animation)
            if rain.id not in combination.content_ids:
                break

        assert list(combination.content_ids) == [audio.id, clock.id]
        assert audio.active
        assert audio.style is style

    matrix.current_content = None


@pytest.mark.parametrize(
    "style",
    [
        AudioStyle.BASS_JELLY,
        AudioStyle.DANCING_PENGUINS,
        AudioStyle.DANCING_ALIENS,
        AudioStyle.LONDON_DRIVE,
        AudioStyle.RAVE,
    ],
)
def test_scene_and_clock_resume_after_doorbell(
    frames: helpers.AudioFrameBuffer,
    monkeypatch: pytest.MonkeyPatch,
    mqtt_client: MqttClient,
    style: AudioStyle,
) -> None:
    """Interrupt and resume an animated background with the clock in front.

    Args:
        frames: Isolated audio transport.
        monkeypatch: Supply an in-memory matrix and run its queue synchronously.
        mqtt_client: Disconnected broker client.
        style: Scene to preserve across the interruption.
    """
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    monkeypatch.setattr(
        "models.matrix.mtrx.RGBMatrix",
        Mock(return_value=Mock(width=64, height=64)),
    )
    monkeypatch.setattr(Matrix, "_start_content_thread", Mock())
    monkeypatch.setattr(ParameterSetting, "_MQTT_CLIENT", mqtt_client, raising=False)
    matrix = Matrix(
        mqtt_client=mqtt_client,
        content_works_with={Clock: {AudioVisualiser}, AudioVisualiser: {Clock}},
    )
    visualiser = AudioVisualiser(style=style)
    clock = Clock()
    combination = Combination()
    alert = GifViewer(path=Path("alert/bell.gif"))
    matrix.register_content(visualiser, clock, combination, alert)
    frames.write(np.zeros(883), 1764, 44100)

    matrix.request_content({"id": visualiser.id, "priority": 10})
    matrix.request_content({"id": clock.id, "priority": 15})
    matrix.current_content, parameters = matrix._get_next_content()
    assert matrix.current_content is combination

    def check_clock_overlay() -> None:
        """Check the clock pixels in place and the scene visible between the digits."""
        digits = clock.get_content()
        mask = digits[:, :, 3] > 0
        assert mask.any()

        x, y = clock.position
        expected = visualiser.get_content().copy()
        region = expected[y : y + clock.height, x : x + clock.width]
        region[mask] = digits[mask]
        np.testing.assert_array_equal(combination.get_content(), expected)

    with closing(iter(combination)) as animation:
        next(animation)
        check_clock_overlay()
        matrix.request_content({"id": alert.id, "priority": 1})
        assert combination.stop_reason is StopType.PRIORITY

    matrix._handle_content_stop(parameters, Mock())
    assert matrix._get_next_content()[0] is alert
    assert matrix._get_next_content()[0] is combination
    with closing(iter(combination)) as resumed:
        next(resumed)
        check_clock_overlay()
        assert combination.content_ids == (visualiser.id, clock.id)
        assert visualiser.active
        assert clock.active
        assert visualiser.style is style
        assert visualiser.priority == 10

    matrix.current_content = None
    alert.image.close()
