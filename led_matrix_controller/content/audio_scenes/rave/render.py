"""Render a composed, beat-lit show on a 64 by 64 LED panel."""

from __future__ import annotations

from functools import cache
from typing import TYPE_CHECKING

import numpy as np

from .crowd import audience
from .hall import X, Y, hall_for, illuminate
from .looks import Crowd, Lighting, Palette

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion
    from content.base import GridView
    from numpy.typing import NDArray

    from .looks import Rave

# Shadow, haze, bright stage, light source and reflected light on the audience.
_COLOURS = {
    Palette.INFERNO: ("130312", "b40029", "ff1137", "ffae31", "ff1bcb"),
    Palette.ULTRAVIOLET: ("0d0421", "481691", "be4bfa", "ffdaff", "c858ff"),
    Palette.ICE_BLUE: ("021129", "074a83", "0dc4fa", "efffff", "35caff"),
    Palette.AMBER: ("190812", "a03916", "ff9334", "fff9cf", "ffae62"),
    Palette.ACID_GREEN: ("03141b", "05634f", "86fc36", "faffb6", "4bfd96"),
    Palette.MONOCHROME: ("101010", "464646", "969696", "ffffff", "d7d7d7"),
    Palette.SPECTRUM: ("0d0629", "4829c4", "f53d7a", "fff9bc", "ff72b4"),
}


@cache
def _palette(palette: Palette) -> NDArray[np.float32]:
    """Build a single lookup for haze and crowd colours.

    Args:
        palette: Selected show colours.

    Returns:
        Two banks of RGB colours indexed by light level.
    """
    shadow, haze, stage, lamp, rim = (
        np.array(list(bytes.fromhex(c))) for c in _COLOURS[palette]
    )
    table = np.empty((512, 3), np.float32)
    index = np.arange(256)
    for i in range(3):
        table[:256, i] = np.interp(
            index,
            [0, 16, 77, 151, 246, 255],
            [0, shadow[i], haze[i], stage[i], lamp[i], min(255, lamp[i] + 28)],
        )
        table[256:, i] = np.interp(
            index,
            [0, 10, 150, 255],
            [0, shadow[i], rim[i], lamp[i]],
        )

    return table


def render_rave(motion: AudioMotion, rave: Rave) -> GridView:
    """Light the selected venue, preserving dark silhouettes as the music fades.

    Args:
        motion: Audio levels, beat movement and animation clocks.
        rave: Selected look and playback controls.

    Returns:
        Opaque RGBA pixels at native resolution.
    """
    look = rave.look
    rig = rave.automatic if look.lighting is Lighting.AUTO else look.lighting
    power = rave.intensity / 100
    light = illuminate(hall_for(look.venue), look.stage, rig, motion, power)
    # Roll bright overlaps towards the lamp colour to keep texture in the haze.
    highlights = np.maximum(light - 175, 0)
    light -= highlights * highlights / (80 + highlights)
    if look.crowd is not Crowd.NONE:
        people = audience(
            look.crowd,
            int(motion.flow * 4) % 24,
            round(2 * motion.bounce * power),
        )
        reflected = people * (0.8 + 0.0048 * light.clip(0, 160))
        light = np.where(people > 0, 256 + reflected, light)

    rgb = np.take(_palette(look.palette), light.astype(np.intp), axis=0, mode="clip")
    if look.palette is Palette.SPECTRUM:
        angle = (X * 0.063 + Y * 0.026 + motion.flow * 0.82)[..., None]
        rainbow = 0.54 + 0.46 * np.cos(angle + np.array([0, 2.094, 4.189], np.float32))
        rgb = rainbow * rgb.max(axis=2, keepdims=True)

    level = (
        motion.kick * 0.86
        + motion.bounce * 0.34
        + motion.bass * 0.36
        + motion.mids * 0.17
    )
    if rig is Lighting.BLACKOUT:
        level = motion.kick**1.4 + motion.bounce * 0.18

    floor = rave.minimum / 100
    exposure = floor + (1 - floor) * power * min(1.0, level + motion.treble * 0.06)
    frame = np.empty((64, 64, 4), dtype=np.int_)
    frame[:, :, :3] = rgb * exposure
    frame[:, :, 3] = 255
    return frame
