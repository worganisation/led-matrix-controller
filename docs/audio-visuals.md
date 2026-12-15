# Designing audio scenes for 64×64

Start with one action you can recognise from across the room. For Bass Jelly, the bell squeezes on the kick and the swimmer rises just afterwards. If those two moments look alike, adjust the silhouette and timing before adding more light.

![Four cues for Bass Jelly, The Watcher, Dancing Aliens and Rave. The bell narrows on attack, the dancers lift their knees on follow-through and the stage lights reveal the crowd.](audio-cues.webp)

From the top, the rows show **Bass Jelly**, **The Watcher**, **Dancing Aliens** and **Rave**. The animation clock stays fixed across the four columns. Watch the pink bell narrow on attack, rise on lift and spread out under sustained bass. These are illustrative inputs to the renderer. Use a continuous audio sequence to judge timing.

<details>
<summary>Render this comparison locally</summary>

Run from the repository root after [development setup](../README.md#development). Change `styles` to compare another animated scene. The command prints a temporary image path and needs neither a broker nor a microphone.

```fish
env PYTHONPATH=led_matrix_controller DEBUG_MODE=1 MQTT_USERNAME=preview MQTT_PASSWORD=preview AUDIO_VISUALISER_SHM_NAME=preview .venv/bin/python -c '
from tempfile import NamedTemporaryFile

from PIL import Image, ImageDraw, ImageFont
from content.audio_motion import AudioMotion
from content.audio_scenes import render_scene
from content.audio_scenes.rave.looks import Rave
from utils.helpers import AudioStyle

styles = [AudioStyle.BASS_JELLY, AudioStyle.THE_WATCHER, AudioStyle.DANCING_ALIENS, AudioStyle.RAVE]
cues = [
    ("Quiet", AudioMotion()),
    ("Attack", AudioMotion(beat=1, kick=1)),
    ("Lift", AudioMotion(beat=1, kick=0.4, lift=0.5, bass=0.8)),
    ("Held bass", AudioMotion(beat=1, bass=1)),
]

size, gap, header = 192, 12, 37
pitch = size + gap
sheet = Image.new("RGB", (pitch * len(cues) + gap, pitch * len(styles) + gap + header), "#10101b")
draw = ImageDraw.Draw(sheet)
font = ImageFont.load_default(size=19)
for col, (label, motion) in enumerate(cues):
    x = gap + col * pitch
    draw.text((x + size // 2, 25), label, "#f7f4ff", font=font, anchor="mm")
    for row, style in enumerate(styles):
        frame = render_scene(style, motion, Rave())
        tile = Image.fromarray(frame[:, :, :3].astype("uint8"))
        sheet.paste(tile.resize((size, size), Image.Resampling.NEAREST), (x, header + gap + row * pitch))

with NamedTemporaryFile(suffix=".webp", delete=False) as output:
    sheet.save(output, format="WEBP", lossless=True)
    print(output.name)
'
```

</details>

## Give each cue a job

[AudioMotion](../led_matrix_controller/content/audio_motion.py) separates a change in energy from its duration. A sustained low note can keep the room lit while the dancers settle.

| Cue | Good use | What to look for |
| --- | --- | --- |
| `kick` | Contract a bell or flash a backlight | A clear first response, even to a short burst. |
| `lift`, `bounce`, `swing` | Propel the swimmer or shift a dancer’s weight | The body follows the attack. `swing` alternates direction. |
| `beat`, `beat_age` | Choose a pose and move through it | Advance once per detected attack. Let a held pose relax when the music stops. |
| `bass` | Expand a bell, open an eye or fill the haze | A held note sustains the effect without repeating the strike. |
| `mids`, `flow` | Bend tentacles or sweep beams | `flow` advances in silence and speeds up with midrange energy. |
| `treble` | Catch a few bubbles or fixtures | Fine highlights leave the main silhouette readable. |

Use `elapsed` for drift independent of the music. A kick can stay bright across several frames. Watch for a change in `beat` to trigger a single event. Track changes come from [the expiring playback feed](../README.md#rave), so a continuous mix can have hundreds of beats and one track ID.

## Make the subject readable

- **Bass Jelly** samples [curved strands](../led_matrix_controller/content/bass_jelly.py) at subpixel intervals before rounding. Follow the tips through the widest sway to catch gaps.
- **The Watcher** keeps [pillars and steps](../led_matrix_controller/content/audio_scenes/visions.py) still. They give the eye a frame of reference as it opens and rises.
- **Dancing Aliens** uses [mirrored poses](../led_matrix_controller/content/audio_scenes/dancers.py). Leave space between hands and heads. For a four-beat routine, check the dancers’ outlines with the same lighting on every beat.
- **Rave** puts [dark heads and arms](../led_matrix_controller/content/audio_scenes/rave/crowd.py) against [bright haze](../led_matrix_controller/content/audio_scenes/rave/render.py). Leave gaps for the light to show through. At the default idle brightness the crowd should be faintly visible. Zero minimum brightness allows complete darkness.

Compare stills at native size before animating a new idea. Enlarge by an integer factor with nearest-neighbour sampling to inspect individual pixels. Then play the same short loop for each variation, including a quiet passage. Check the clock over the scene at both scales, especially during a flash.

## Fit the controller

1. For another animated style, add an [`AudioStyle`](../led_matrix_controller/utils/helpers.py) and register the renderer in [`render_scene`](../led_matrix_controller/content/audio_scenes/render.py). A renderer taking only `AudioMotion` can return a Pillow RGB image through `_SCENES`. The final frame from `render_scene` is opaque RGBA, indexed by row then column, with shape `(64, 64, 4)`, channels in 0–255 and alpha 255.
2. Use the existing `audio-visualiser` queue entry so alerts can interrupt and the clock can share the panel. The [capture worker](../led_matrix_controller/audio_processor.py) writes one normalised FFT per read to `AudioFrameBuffer`. [AudioVisualiser](../led_matrix_controller/content/audio_visualiser.py) advances motion on playback ticks and redraws animated scenes at most 40 times a second. Use elapsed time for motion so repeated frames and interruptions preserve timing. Spectrum uses its own frequency mapping.
3. Decode assets during `AudioVisualiser.__post_init__`, before the matrix driver drops filesystem privileges. Copy cached backgrounds before drawing. Keep caches bounded for changing poses and avoid file access in the frame loop.
4. For another Rave show, compose a [`Look`](../led_matrix_controller/content/audio_scenes/rave/looks.py) from venue, crowd, stage, lighting and palette. Keep a visible audience in new shows, including shuffled mixes. Try new parts with contrasting palettes and stages because random shuffle can pair them independently. Give each new crowd a named preset so preset-only shuffle can reach it.

## Check the controls and the motion

- **Audio** — [Audio tests](../tests/test_audio.py) feed a 75 Hz burst, a held note and silence through the FFT. Compare idle and driven frames at identical `elapsed` and `flow` so drift cannot pass for a reaction. Isolate mids and treble with 700 Hz and 7 kHz tones. Check that a missed read briefly holds the last spectrum, a stalled stream settles to silence and a doorbell interruption returns to the scene with the clock.
- **Choreography** — [Dance tests](../tests/content/test_alien_routines.py) compare foreground masks across a full rotation. For a new gesture, check the entrance, the most extended pose and the return to rest.
- **MQTT** — Expose controls as typed settings through [discovery](../led_matrix_controller/utils/mqtt_discovery.py). Preserve existing IDs and payloads. [Rave tests](../tests/test_rave.py) exercise a live edit during shuffle and retained replay. A preset is a one-shot command. Its five parts persist. Apply edits and shuffle under `rave_lock`, then draw from a snapshot outside the lock. The part subscriptions use MQTT 5 `noLocal` so the controller’s own saved choices cannot echo back as fresh edits.
- **Dashboard** — Check the actual entities and options on the deployed controller. Keep existing controls usable when an optional selector is absent. For example, verify clock scale and X/Y position on a controller without a layout selector. Test a missing entity separately from one reporting `unavailable`.

See the [audio visualiser reference](../README.md#audio-visualiser) for the user-facing settings and [frame tracing](../README.md#frame-tracing) for Pi timing.
