"""Project the selected scene onto the matrix's foreground-compatible RGBA grid."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from content.bass_jelly import bass_jelly
from utils.helpers import AudioStyle

from .dancers import (
    DEFAULT_GROOVINESS,
    dancing_aliens,
    dancing_penguins,
    dancing_skeleton,
)
from .encounters import alien_abduction, disco_toast
from .godzilla_vs_kong import godzilla_vs_kong
from .london import london_drive
from .rave import render_rave
from .visions import neon_drive, prism_bloom, the_watcher

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion
    from content.base import GridView

    from .rave.looks import Rave

_SCENES = {
    AudioStyle.DANCING_PENGUINS: dancing_penguins,
    AudioStyle.DANCING_SKELETON: dancing_skeleton,
    AudioStyle.ALIEN_ABDUCTION: alien_abduction,
    AudioStyle.DISCO_TOAST: disco_toast,
    AudioStyle.THE_WATCHER: the_watcher,
    AudioStyle.NEON_DRIVE: neon_drive,
    AudioStyle.LONDON_DRIVE: london_drive,
    AudioStyle.PRISM_BLOOM: prism_bloom,
    AudioStyle.GODZILLA_VS_KONG: godzilla_vs_kong,
}


def render_scene(
    style: AudioStyle,
    motion: AudioMotion,
    rave: Rave,
    *,
    alien_grooviness: int = DEFAULT_GROOVINESS,
) -> GridView:
    """Draw one scene using the shared audio clock.

    Args:
        style: Selected animated style.
        motion: Current audio envelopes and beat cues.
        rave: Venue controls and active automatic lighting.
        alien_grooviness: Dance intensity for the two disco partners, in percent.

    Returns:
        A native 64 by 64 RGBA frame.
    """
    if style is AudioStyle.BASS_JELLY:
        return bass_jelly(motion)

    if style is AudioStyle.RAVE:
        return render_rave(motion, rave)

    image = (
        dancing_aliens(motion, alien_grooviness)
        if style is AudioStyle.DANCING_ALIENS
        else _SCENES[style](motion)
    )

    return np.asarray(image.convert("RGBA"), dtype=np.int_)
