"""Character choreography for the ice rink, disco and moonlit graveyard."""

from __future__ import annotations

from functools import cache
from math import sin
from typing import TYPE_CHECKING, Final, NamedTuple

from PIL import Image, ImageDraw
from utils.const import ASSETS_DIRECTORY

from .pixels import sky, stars

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion

_INK = "#09112d"
_SNOW = "#ecfdff"
_GOLD = "#ffb030"
_LEAD: Final = 32
_BLINK: Final = 0.99
DEFAULT_GROOVINESS: Final = 50
_SIDE_KICK_BEAT: Final = 3
_FREQUENT_ROUTINES: Final = 75
_ROUTINE_TIMEOUT: Final = 0.75
_ROUTINE_FPS: Final = 32


def _penguin(
    draw: ImageDraw.ImageDraw,
    motion: AudioMotion,
    centre: int,
    floor: int,
    radius: int,
    scarf: str,
) -> None:
    """Waddle, lift one foot and throw the opposite flipper into the air.

    Args:
        draw: Ice rink canvas.
        motion: Beat and movement cues.
        centre: Resting column.
        floor: Ice level at the feet.
        radius: Belly radius in pixels.
        scarf: Colour of the scarf and earmuffs.
    """
    step = motion.swing if centre == _LEAD else -motion.swing
    x = centre + round(2 * step + sin(motion.flow * 2 + centre))
    y = floor - radius - 2 - round(4 * motion.bounce)
    head = x + round(2 * step)
    eyes = y - radius
    neck = y - (3 if centre == _LEAD else 1)
    draw.ellipse((centre - radius, floor - 1, centre + radius, floor + 2), "#437cba")

    for side in (-1, 1):
        foot = x + side * (radius // 2 + round(2 * max(0, step * side)))
        sole = y + radius - round(3 * max(0, step * side))
        draw.ellipse((foot - 3, sole - 1, foot + 3, sole + 2), _GOLD, "#b74b1c")

        tip = x + side * (radius + 4)
        height = y + round(5 - 10 * motion.bounce + 6 * side * step)
        draw.line((x, y - 3, tip, height), _INK, 4)
        draw.line((x, y - 4, tip, height - 1), "#24477a", 1)

    draw.ellipse((x - radius, y - radius, x + radius, y + radius), _INK)
    draw.ellipse((x - radius + 3, y - 5, x + radius - 3, y + radius - 1), "#a3d8fa")
    draw.ellipse((x - radius + 3, y - 4, x + radius - 4, y + radius - 3), _SNOW)
    draw.circle((head, eyes), radius - 1, _INK)
    draw.arc(
        (head - radius, eyes - radius, head + radius, eyes + radius),
        170,
        370,
        scarf,
        2,
    )
    for side in (-1, 1):
        cheek = head + side * (radius // 3)
        draw.circle((cheek, eyes + 1), radius // 2, _SNOW)
        draw.circle((head + side * (radius - 1), eyes), 2, scarf)
        if sin(motion.elapsed * 2 + centre) > _BLINK:
            draw.line((cheek - 1, eyes, cheek + 1, eyes), _INK)
        else:
            draw.circle((cheek, eyes), 1, _INK)
            draw.point((cheek, eyes - 1), "#8bbcf1")

    draw.polygon((head - 2, eyes + 2, head + 2, eyes + 2, head, eyes + 4), "#ff962d")
    draw.line((x - radius + 1, neck, x + radius - 1, neck), scarf, 3)
    end = x + round(5 + 3 * sin(motion.flow * 4))
    draw.line((x + 3, neck, end, y + 3), scarf, 3)
    draw.line((end - 1, y + 1, end + 1, y + 1), "white")


def dancing_penguins(motion: AudioMotion) -> Image.Image:
    """Stage a trio of penguins on ice below an aurora.

    Args:
        motion: Current sound and timing cues.

    Returns:
        The ice rink and dancers.
    """
    image = sky("#071340", "#408eef").copy()
    draw = ImageDraw.Draw(image)
    for x in range(64):
        y = round(11 + 4 * sin(x * 0.14 + motion.flow) + 2 * sin(x * 0.25))
        draw.line((x, y - 6, x, y), "#176395")
        draw.line((x, y - 3, x, y), (35, round(155 + 95 * motion.bass), 196))
        draw.point((x, y), "#73ffdb")

    draw.polygon(
        (0, 27, 12, 16, 21, 26, 37, 15, 49, 26, 59, 18, 64, 23, 64, 41, 0, 41),
        "#80b5ee",
    )
    for x, y in ((12, 16), (37, 15), (59, 18)):
        draw.polygon((x - 7, y + 6, x, y, x + 6, y + 6, x, y + 4, x - 2, y + 6), _SNOW)
        draw.polygon((x, y + 4, x + 13, y + 13, x + 5, y + 16), "#476bbb")

    draw.rectangle((0, 37, 63, 63), "#8ee1fa")
    draw.line((0, 37, 63, 37), _SNOW, 2)
    for i in range(32):
        x = (i * 17 + 3) % 64
        y = (i * 19) % 24 + 40
        draw.line((x, y, x + i % 8, y), "#65bae5" if i % 2 else "#c1f9ff")
        draw.point((x, (i * 23 + int(motion.elapsed * (3 + i % 6))) % 38), _SNOW)

    _penguin(draw, motion, 11, 44, 7, "#ffb52d")
    _penguin(draw, motion, 52, 44, 7, "#b440e7")
    _penguin(draw, motion, _LEAD, 58, 10, "#f52155")
    return image


class _AlienStep(NamedTuple):
    """Movement shared by the arms, legs and torso on one beat."""

    beat: int
    bounce: float
    swing: float
    accent: float
    jump: float
    lean: float


def _alien_step(motion: AudioMotion, grooviness: int, direction: int) -> _AlienStep:
    """Scale the basic steps and blend in stronger moves above the midpoint.

    Args:
        motion: Beat count and bass envelopes.
        grooviness: Dance intensity in percent.
        direction: Orientation of the mirrored choreography.

    Returns:
        Joint movement for this dancer on the current frame.
    """
    beat = motion.beat % 4
    level = grooviness / DEFAULT_GROOVINESS
    scale = min(1.0, 0.2 + 0.8 * level)
    bounce = motion.bounce * scale
    accent = max(0.0, level - 1) * min(1.0, 1.3 * motion.bounce + 0.2 * motion.kick)
    jump = accent if beat == 0 else 0.0
    swing = motion.swing * direction * scale * (1 - jump)
    lean = direction * (accent - jump) * (1 if beat % 2 else -1)

    return _AlienStep(beat, bounce, swing, accent, jump, lean)


def _arm_pose(step: _AlienStep, flow: float, side: int) -> tuple[int, int, int]:
    """Blend a wave into a disco point, a balancing reach or a jump.

    Args:
        step: Current dance movement.
        flow: Midrange-driven movement clock.
        side: Arm on the left or right of the dancer.

    Returns:
        Elbow height and horizontal and vertical wrist offsets.
    """
    wave = -2 + 8 * step.swing * side + 2 * sin(flow * 5 + side)
    if step.beat == 0:
        wave = -2 - 10 * step.bounce
        elbow, reach, target = -6, 13, -14
    elif step.beat == _SIDE_KICK_BEAT:
        elbow, reach, target = 0, 13, 0
    elif side * step.swing > 0:
        elbow, reach, target = -7, 13, -17
    else:
        elbow, reach, target = 4, 5, 6

    extension = 1 - (1 - step.accent) ** 2
    return (
        round(1 + extension * (elbow - 1)),
        round(12 + extension * (reach - 12)),
        round(wave + extension * (target - wave)),
    )


def _alien_legs(
    draw: ImageDraw.ImageDraw,
    step: _AlienStep,
    centre: int,
    hip: int,
    waist: int,
    colour: str,
    shadow: str,
) -> None:
    """Plant the supporting foot and extend the knees for kicks and jumps.

    Args:
        draw: Dance floor canvas.
        step: Current dance movement.
        centre: Dancer's resting column.
        hip: Current hip column.
        waist: Row where the legs meet the torso.
        colour: Skin highlight.
        shadow: Skin shadow.
    """
    for side in (-1, 1):
        knee_lift = max(0.0, side * step.lean)
        kick = knee_lift if step.beat == _SIDE_KICK_BEAT else 0.0
        foot = centre + side * (7 + round(5 * kick + 4 * step.jump))
        heel = 54 - round(
            8 * max(0, side * step.swing) + 2 * knee_lift + 6 * kick + 9 * step.jump,
        )
        knee = (hip + side * 6, heel - 6 + round(5 * kick))
        leg = (hip, waist, *knee, foot, heel)
        draw.line(leg, shadow, 4)
        draw.line(leg, colour, 2)
        draw.ellipse((foot - 3, heel - 1, foot + 3, heel + 1), colour)


def _alien(
    draw: ImageDraw.ImageDraw,
    motion: AudioMotion,
    centre: int,
    colour: str,
    shadow: str,
    direction: int,
    grooviness: int,
) -> None:
    """Dance with hinged elbows, alternating knees and bobbing antennae.

    Args:
        draw: Dance floor canvas.
        motion: Current sound and timing cues.
        centre: Dancer's resting column.
        colour: Skin highlight.
        shadow: Skin shadow.
        direction: Orientation of the mirrored choreography.
        grooviness: Percentage controlling step size and extra moves.
    """
    step = _alien_step(motion, grooviness, direction)
    hip = centre + round(3 * step.swing - step.lean)
    chest = centre - round(2 * step.swing + 2 * step.lean)
    lift = 4 * step.bounce + 2 * step.accent + 3 * step.jump
    y = 37 - round(lift + sin(motion.flow * 3) * 1.2)
    head = y - 9
    draw.ellipse((centre - 11, 53, centre + 11, 57), "#180f3a")
    _alien_legs(draw, step, centre, hip, y + 5, colour, shadow)

    for side in (-1, 1):
        bend, reach, height = _arm_pose(step, motion.flow, side)
        wrist = centre + side * reach
        hand = y + height
        arm = (chest, y, chest + side * 9, y + bend, wrist, hand)
        draw.line(arm, shadow, 4)
        draw.line(arm, colour, 2)
        draw.circle((wrist, hand), 2, colour)
        draw.line((wrist + side, hand, wrist + side * 2, hand - 3), colour)

        tip = chest + side * 7 + round(sin(5 * motion.flow + side) * 2)
        draw.line((chest, head, tip, head - 10), colour)
        draw.circle((tip, head - 10), 1, "#fff8a8")

    draw.ellipse((chest - 4, y - 2, chest + 4, y + 7), shadow)
    draw.line((chest, y + 1, hip, y + 6), colour, 5)
    draw.line((chest - 4, y, chest + 4, y), "#ffea58", 2)
    draw.ellipse((chest - 10, head - 7, chest + 10, head + 6), shadow)
    draw.ellipse((chest - 10, head - 8, chest + 10, head + 4), colour)
    draw.polygon((chest - 8, head + 2, chest, head + 8, chest + 8, head + 2), colour)
    for side in (-1, 1):
        eye = chest + side * 5
        draw.polygon(
            (
                eye + side * 2,
                head - 3,
                eye - side,
                head - 2,
                eye - side * 3,
                head + 2,
                eye,
                head + 2,
                eye + side * 2,
                head,
            ),
            _INK,
        )
        draw.point((eye, head - 1), "white")

    draw.arc((chest - 2, head + 2, chest + 2, head + 5), 0, 180, _INK)


@cache
def load_dance_sheet() -> Image.Image:
    """Decode and cache the transparent poses for Egyptian, Thriller, YMCA and the Dab.

    Returns:
        One row per beat, with four consecutive rows for each routine.
    """
    with Image.open(ASSETS_DIRECTORY / "images" / "alien-dances.png") as sheet:
        return sheet.convert("RGBA")


def _routine_frame(motion: AudioMotion, grooviness: int) -> Image.Image | None:
    """Advance each routine one pose per kick and hold it between kicks.

    Args:
        motion: Playback clock and detected beat count.
        grooviness: Dance intensity controlling the gap between routines.

    Returns:
        The dancers on a transparent background, or None for the regular steps.
    """
    if (
        grooviness <= DEFAULT_GROOVINESS
        or not motion.beat
        or motion.beat_age >= _ROUTINE_TIMEOUT
    ):
        return None

    phrase, beat = divmod(motion.beat - 1, 4)
    interval = 2 if grooviness >= _FREQUENT_ROUTINES else 4
    if (phrase + 1) % interval:
        return None

    sheet = load_dance_sheet()
    routine = phrase // interval
    row = (routine * 4 + beat) % (sheet.height // 64)
    column = min(int(motion.beat_age * _ROUTINE_FPS), sheet.width // 64 - 1)
    x, y = column * 64, row * 64
    return sheet.crop((x, y, x + 64, y + 64))


def dancing_aliens(motion: AudioMotion, grooviness: int) -> Image.Image:
    """Light the disco and alternate regular steps with four-beat routines.

    Args:
        motion: Current sound and timing cues.
        grooviness: Dance intensity from zero to 100 percent.

    Returns:
        A mirror-ball dance floor with two aliens.
    """
    image = sky("#140832", "#9821aa").copy()
    draw = ImageDraw.Draw(image)
    for side in (-1, 1):
        x = 32 + side * 28
        target = 32 + round(24 * sin(motion.flow * 2)) * side
        draw.polygon((x, 0, target - 9, 48, target + 9, 48), "#54229a")

    for i in range(16):
        height = round(
            (5 + 16 * motion.bass + 7 * motion.mids)
            * (0.7 + 0.3 * sin(3 * motion.flow + i)),
        )
        draw.rectangle((i * 4, 46 - height, i * 4 + 2, 46), "#d336b7")

    draw.line((32, 0, 32, 5), "#91b2ff")
    draw.circle((32, 9), 6, "#605cbc", "#e6f2ff")
    for i in range(12):
        x = 28 + ((i * 5 + int(motion.flow * 7)) % 9)
        draw.point((x, 6 + i % 4 * 2), "#fafaff")

    stars(draw, motion, 23)
    draw.rectangle((0, 47, 63, 63), "#270d4c")
    for x in range(-64, 129, 12):
        draw.line((32 + (x - 32) // 3, 47, x, 63), "#9c47ca")

    for y in (47, 50, 55, 62):
        draw.line((0, y, 63, y), "#29cbee")

    if (routine := _routine_frame(motion, grooviness)) is not None:
        image.paste(routine, mask=routine)
        return image

    _alien(draw, motion, 16, "#93fa45", "#25b77b", 1, grooviness)
    _alien(draw, motion, 48, "#ff83de", "#b43ebf", -1, grooviness)
    return image


def _bone(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
) -> None:
    """Join two articulated joints with a highlighted bone.

    Args:
        draw: Graveyard canvas.
        start: Proximal joint coordinates.
        end: Distal joint coordinates.
    """
    draw.line((start, end), "#77b4d3", 3)
    draw.line((start, end), "#fffbd7")
    draw.circle(start, 1, _SNOW)
    draw.circle(end, 1, _SNOW)


def _skull(draw: ImageDraw.ImageDraw, x: int, y: int, motion: AudioMotion) -> None:
    """Chatter a grinning skull's jaw beneath a purple top hat.

    Args:
        draw: Graveyard canvas.
        x: Centre column.
        y: Eye line.
        motion: Current sound and timing cues.
    """
    teeth = y + 7 + round(2 * motion.kick)
    draw.rounded_rectangle((x - 6, y + 2, x + 6, teeth), 2, "#a2c4de")
    draw.rounded_rectangle((x - 9, y - 8, x + 9, y + 5), 6, "#fff8d3")
    for side in (-1, 1):
        eye = x + side * 4
        draw.circle((eye, y), 3, "#241036")
        draw.circle((eye, y), round(motion.bass), "#ff6651")

    draw.polygon((x, y + 1, x - 1, y + 3, x + 1, y + 3), _INK)
    draw.rectangle((x - 4, y + 5, x + 4, teeth - 1), _INK)
    for dx in range(-4, 5, 2):
        draw.point((x + dx, y + 5), _SNOW)
        draw.point((x + dx, teeth - 1), _SNOW)

    draw.rectangle((x - 6, y - 13, x + 5, y - 7), "#472085", "#b36bff")
    draw.line((x - 6, y - 8, x + 5, y - 8), "#ff6e3a", 2)
    draw.line((x - 10, y - 6, x + 8, y - 6), "#9466fe", 2)


def dancing_skeleton(motion: AudioMotion) -> Image.Image:
    """Kick and point on alternate beats under a harvest moon.

    Args:
        motion: Current sound and timing cues.

    Returns:
        A top-hatted skeleton dancing in a moonlit cemetery.
    """
    image = sky("#100829", "#672c93").copy()
    draw = ImageDraw.Draw(image)
    stars(draw, motion, 37)
    draw.circle((53, 10), 8, "#ec7858")
    draw.circle((53, 10), 7, "#ffce6d")
    draw.polygon((0, 37, 13, 43, 35, 49, 54, 39, 64, 36, 64, 64, 0, 64), "#19123f")
    for column in (3, 12, 50, 60):
        y = 40 + column % 5
        draw.line((column, y - 6, column, y + 10), _INK, 3)
        draw.line((column - 4, y - 2, column + 4, y - 2), _INK, 2)
        draw.line((column, y - 6, column, y - 4), "#8c66b0")

    draw.ellipse((8, 54, 55, 63), "#472075")
    draw.ellipse((17, 56, 47, 60), _INK)
    hip = 32 + round(4 * motion.swing)
    chest = 32 - round(3 * motion.swing + sin(motion.flow * 2))
    y = 32 - round(4 * motion.bounce + sin(motion.flow * 2))
    for side in (-1, 1):
        kick = motion.bounce if motion.beat % 4 == 0 else max(0, side * motion.swing)
        foot = (32 + side * round(9 + 9 * kick), 57 - round(11 * kick))
        knee = (hip + side * 8, y + 16 - round(6 * kick))
        _bone(draw, (hip + side * 3, y + 9), knee)
        _bone(draw, knee, foot)
        draw.line((foot, (foot[0] + side * 4, foot[1])), _SNOW, 3)

        raise_hand = (
            motion.bounce if motion.beat % 4 == 0 else max(0, -side * motion.swing)
        )
        elbow = (chest + side * 12, y + 4 - round(9 * raise_hand))
        hand = (chest + side * 19, y - 2 - round(12 * raise_hand + 3 * motion.mids))
        _bone(draw, (chest + side * 4, y - 4), elbow)
        _bone(draw, elbow, hand)
        for finger in (-2, 0, 2):
            draw.line(
                (hand, (hand[0] + side * 3 + finger, hand[1] - 3 + abs(finger))),
                _SNOW,
            )

    _bone(draw, (hip, y + 8), (chest, y - 6))
    draw.line((hip - 4, y + 8, hip, y + 10, hip + 4, y + 8), _SNOW, 3)
    for rib in range(3):
        row = y - 3 + 3 * rib
        width = 7 - rib
        spine = chest + round((hip - chest) * (row + 6 - y) / 14)
        draw.arc((spine - width, row - 2, spine + width, row + 2), 0, 180, _SNOW)

    _skull(draw, chest - round(2 * motion.swing), y - 13, motion)
    return image
