# [![LED Matrix Controller · London Drive and Bass Jelly on two 64×64 panels](readme/cover.gif)](readme/4096.mp4?raw=true)

This Raspberry Pi drives 4,096 RGB LEDs. I choose what to display from [Home Assistant](https://github.com/worgarside/home-assistant) over MQTT. The same panel that tells the time can put on a gig, grow a garden in the rain or follow a 3D print one layer at a time.

**[Music](#music)** · [Rave presets](readme/rave.md) · [Everyday displays](#everyday-displays) · [Simulations](#simulations) · [3D printing](#on-the-print-bed) · [Controls](#content) · [Development](#development) · [Deployment](#deployment)

## Music

**[Download side A · 4,096](readme/4096.mp4?raw=true)** &nbsp; / &nbsp; **[Download side B · Rave](readme/rave.mp4?raw=true)** &nbsp; · &nbsp; Two one-minute MP4s with sound. Both contain flashing lights.

Listen for the first kick. The BMW bounces, the pink jellyfish contracts and a slice of toast leaves the toaster.

*4,096* is an original 128 BPM track. The controller analysed it in 10 ms chunks, picked out all 108 kicks and drew each scene at 64×64. The videos enlarge those pixels and show the kick, bass, mids and treble readings underneath. Side A features all 13 styles, with a solo for Godzilla vs Kong when the beat drops. Side B takes the same track through every Rave preset.

### 00:00 · London to the kitchen

| London Drive | Bass Jelly | Disco Toast |
| :---: | :---: | :---: |
| ![A grey BMW passes Big Ben and the London Eye](readme/audio/london-drive.gif) | ![Pink, cyan and violet jellyfish pulsing underwater](readme/audio/bass-jelly.gif) | ![A slice in sunglasses jumps out of a pink toaster](readme/audio/disco-toast.gif) |
| Kicks flare the twin exhausts. Big Ben keeps London time. | A kick squeezes the bell. A long bass note keeps it glowing. | The kick launches the toast. The midrange makes it sing. |

### 00:15 · After dark

| Neon Drive | Rave | Prism Bloom |
| :---: | :---: | :---: |
| ![A sports car races towards a striped sunset](readme/audio/neon-drive.gif) | ![Fireworks above a festival crowd and a pyramid stage](readme/audio/rave.gif) | ![Pink and blue petals turn and expand](readme/audio/prism-bloom.gif) |
| The suspension bounces as the road rolls under the car. | Watch the sky on the first kick of **After Dark**. | Bass opens the petals. Treble lights up the tips. |

### 00:30 · The breakdown

| Alien Abduction | The Watcher | Spectrum |
| :---: | :---: | :---: |
| ![A flying saucer lifts a spotted cow](readme/audio/alien-abduction.gif) | ![An eye opens above a candlelit staircase](readme/audio/the-watcher.gif) | ![Blue and mint frequency bands cross the panel](readme/audio/spectrum.gif) |
| The saucer scans the field between kicks. Each hit lifts the cow. | Watch the eye narrow as the bass falls away and the halo keeps turning. | Each frequency has a place on the panel. Louder notes push its colour towards mint in this mix. |

### 00:37.5 · The skyline is an equaliser

| Godzilla vs Kong | How to read the city |
| :---: | :--- |
| ![Kong punches, Godzilla stomps and a blue beam crosses the skyline](readme/audio/godzilla-vs-kong.gif) | Kicks alternate between a punch and a stomp. Sustained bass charges Godzilla’s breath. In [Side A](readme/4096.mp4?raw=true), match the ten towers to the ten meters beside them, from bass on the left to treble on the right. A lit window holds each peak as the other lights fall. |

### 00:45 · Last dance

| Dancing Penguins | Dancing Aliens | Dancing Skeleton |
| :---: | :---: | :---: |
| ![Three penguins stepping under an aurora](readme/audio/dancing-penguins.gif) | ![Two aliens mirror each other beneath a disco ball](readme/audio/dancing-aliens.gif) | ![A skeleton dances under a harvest moon](readme/audio/dancing-skeleton.gif) |
| Three penguins swap feet and flap under the northern lights. | At 86% [Grooviness](#dancing-aliens) the pair trade four ordinary steps for four beats of choreography. | Follow the kicks from the feet to the chattering jaw. |

Choose any of the 13 styles in [Audio visualiser](#audio-visualiser). To see how a kick turns into movement, [compare four moments from the renderer](docs/audio-visuals.md).

### Inside Rave

[**Watch all 21 shows with sound**](readme/rave.mp4?raw=true) · [Browse the preset gallery](readme/rave.md) · [Mix your own](#rave)

| Golden Hour | One Love | Stage Dive |
| :---: | :---: | :---: |
| ![Sunset behind the festival pyramid](readme/rave/golden-hour.gif) | ![A fan frames the red stage in a heart](readme/rave/one-love.gif) | ![A crowd surfer floats over raised hands](readme/rave/stage-dive.gif) |
| Flags ripple against the sunset. | Look for the heart made by two hands in the front row. | A pair of feet bobs above the crowd in Press Halls. |

## Everyday displays

| [Clock](#clock) | Now Playing | [Snake](#snake) |
| :---: | :---: | :---: |
| ![Clock changes from large centred digits to a small top row over rain](readme/clock.gif) | ![A record sleeve scales from the full panel to a smaller square](readme/display/now-playing.gif) | ![A green snake steers towards red apples under a scoreboard](readme/snake.gif) |
| See the Centred and Compact layouts either side of midnight. | The player supplies the album art. Shrink the sleeve to share space with the clock. | It finds its own way to the apples. The crown marks the best score. |

| Door | Bell |
| :---: | :---: |
| ![Door animation followed by the closed door](readme/display/door.gif) | ![A gold bell swings against a black background](readme/display/bell.gif) |
| The panel can show the moving door or hold the closed image for five seconds. | The bell can interrupt a game. Snake waits for it to finish, then carries on from the same square. |

## Simulations

| [Raining Grid](#raining-grid) | Rain and plants · 8× | [Sorting Algorithms](#sorting-algorithms) |
| :---: | :---: | :---: |
| ![Blue drops hit the bottom of the display and splash](readme/raining-grid.gif) | ![Green shoots spread upwards as rain falls](readme/raining-grid-plants.gif) | ![Coloured bars shuffle and settle into a rainbow staircase](readme/sorting-algorithms.gif) |
| Home Assistant sets the rain chance. Drops splash when they hit the ground. | Rain feeds the shoots. A dry spell lets the garden die back. | Cocktail shaker and comb sort take turns building the same staircase in this time-lapse. |

[**See all ten sorts side by side**](#sorting-algorithms) · [Preview seven cellular simulations](readme/simulations.md)

## On the print bed

Both views use the same spiral vase. The controller reads a sample toolpath for the demo. On the printer it follows the current OctoPrint job.

| Live Print Bed · time-lapse | Spinning Model · real time |
| :---: | :---: |
| ![A cyan vase grows layer by layer, then turns after the head parks](readme/display/live-print-bed.gif) | ![A fluted vase turns on black above a mint progress bar](readme/display/spinning-model.gif) |
| The head moves along the rail and the bed slides underneath. The amber strip turns green when the print finishes. | The complete model turns once every four seconds. The optional bottom row shows progress, sped up here to span one turn. |

[Switch views, adjust the filament colour or connect OctoPrint](#prusa-print-preview).

## Content

Use these controls in Home Assistant or publish the corresponding MQTT messages. [Back to the gallery](#music).

### Clock

Choose **Layout** in Clock settings (`select.mtrxpi_clock_layout`). **Auto** uses the compact clock while Rave or Godzilla vs Kong is visible behind it and centres the large clock everywhere else. Switching scenes moves the clock on the next frame. **Compact** keeps the clock at X 18, Y 1 at scale 1. **Centred** keeps it at X 5, Y 27 at scale 2 on the 64×64 panel. **Custom** uses the saved X, Y and scale controls. Switching layouts preserves these values.

The clock follows panel brightness by default. Enable `switch.mtrxpi_clock_independent_brightness` and set `number.mtrxpi_clock_brightness` to keep the white digits and separators at a fixed brightness. For example, a 60% clock stays at 60% over a 20% background. Foreground layers covering the clock keep their own brightness.

#### Parameters

| Name | Description |
|------|-------------|
| `independent_brightness` | Use the clock brightness instead of the panel setting (default off) |
| `brightness` | Clock brightness from 1 to 100% (default 50%) |
| `layout` | `"auto"` (default), `"compact"`, `"centred"` or `"custom"` on `/mtrxpi/clock/parameter/layout` |
| `scale` | Custom clock scale, either 1 or 2 |
| `x_pos` | X position of the content |
| `y_pos` | Y position of the content |

### Audio visualiser

See [Designing audio scenes for 64×64](docs/audio-visuals.md) for a visual comparison of beat responses, an offline preview command and checks for new scenes.

Choose a style with `select.mtrxpi_audio_visualiser_style` in Home Assistant or send the corresponding retained JSON string to `/mtrxpi/audio-visualiser/parameter/style`. The controller reports the selected value on `/mtrxpi/audio-visualiser/parameter/style/state`. You can switch during playback. All styles use the same `audio-visualiser` queue entry, draw behind the clock and resume after higher-priority alerts.

<details>
<summary>Style names, MQTT payloads and audio responses</summary>

| Home Assistant style | MQTT payload | Response to the microphone or aux input |
| --- | --- | --- |
| Spectrum (default) | `"spectrum"` | Maps frequency magnitudes to the configured colour gradient and focal points. |
| Bass Jelly | `"bass_jelly"` | Jellyfish contract on kicks, glow with sustained bass and drift in silence. |
| Dancing Penguins | `"dancing_penguins"` | Three penguins alternate feet and flap under an aurora. |
| Dancing Aliens | `"dancing_aliens"` | Two disco partners mirror each other. Grooviness takes them from a gentle two-step to disco points, side kicks and star jumps. |
| Dancing Skeleton | `"dancing_skeleton"` | A skeleton kicks, points and chatters its teeth under a harvest moon. |
| Alien Abduction | `"alien_abduction"` | A saucer lifts a cow with each kick. |
| Disco Toast | `"disco_toast"` | Toast pops out on the beat and sings along to the midrange. |
| The Watcher | `"the_watcher"` | Bass opens a floating eye above a candlelit staircase. |
| Neon Drive | `"neon_drive"` | A sports car bounces and flares its exhaust on a neon highway. |
| London Drive | `"london_drive"` | A grey 2016 BMW 1 Series passes a black cab, a No. 15 double-decker, a Royal Mail van, an ambulance, a classic Mini and an ice cream van in a shuffled order with varying gaps. Big Ben shows London time. Each kick bounces the suspension and flares both exhaust tips on the left. Bass brightens the reflections, mids speed up the traffic and treble sparkles on the London Eye. |
| Prism Bloom | `"prism_bloom"` | Rotating petals expand with the bass and shimmer with the treble. |
| Godzilla vs Kong | `"godzilla_vs_kong"` | Kong punches and Godzilla stomps on alternating kicks. The ten towers light up from bass on the left to treble on the right, with one window holding each peak. Sustained bass charges Godzilla’s breath, mids open their jaws and treble scatters sparks. |
| Rave | `"rave"` | Backlights pick out a crowd on each kick. Bass fills the haze, mids move the beams and treble catches the fixtures. |

</details>

The audio processor reads `chunk_size` samples per update. At the default 44,100 Hz and 441 samples, Spectrum analyses each 10 ms chunk. The animated scenes share a rolling 40 ms Hann window updated every 10 ms for 25 Hz frequency spacing. Switching between them preserves the audio window and beat count. The processor writes one normalised FFT to the shared frame buffer per read.

#### Dancing Aliens

Select **Dancing Aliens** on the Audio tab and adjust **Grooviness** (`number.mtrxpi_audio_visualiser_alien_grooviness`). At 0% the pair bob and mark time. At 50% (the default) they lift alternate knees and throw both arms up every fourth beat. Turn it higher for more pronounced disco points, side kicks and star jumps.

Above 50%, the pair add a four-beat routine after every twelve regular steps. From 75% up they alternate four regular steps with four beats of choreography. Each step follows a detected kick. In silence they settle back into a gentle bob.

The routines cycle through Walk Like an Egyptian, Thriller arms, Y–M–C–A, the Dab, Running Man, the Sprinkler, the Can-can, a breakdance freeze, the Floss, the Worm, a high and low five, and a toe-touch jump.

For MQTT, send a retained integer from 0 to 100 to `/mtrxpi/audio-visualiser/parameter/alien-grooviness`. The controller reports the value on the same topic with `/state` appended. This setting only affects Dancing Aliens.

#### Rave

Choose **Rave** under Audio Visualiser Style, then choose a show with `select.mtrxpi_audio_visualiser_rave_preset`. Printworks is the starting look. Each preset sets five independent controls. To put the violet eclipse in the red hall, start with The Ritual, select Press Halls for the venue and choose Inferno for the palette.

[Preview all 21 presets](readme/rave.md) · [Download the tour with sound](readme/rave.mp4?raw=true)

<details>
<summary>All five settings for each preset</summary>

| Preset | Venue | Crowd | Stage | Lighting | Palette |
| --- | --- | --- | --- | --- | --- |
| Printworks | Press Halls | Packed | Monolith | Industrial | Inferno |
| The Ritual | Cathedral | On Shoulders | Eclipse | Hypnotic | Ultraviolet |
| Sub Zero | Warehouse | Hands Up | LED Wall | Laser Tunnel | Ice Blue |
| Closing Set | Outdoor Festival | Hands Up | DJ Booth | Euphoric | Amber |
| Alien Transmission | The Void | Sparse | Giant Eye | Hypnotic | Acid Green |
| Berlin Underground | Warehouse | Packed | DJ Booth | Blackout | Monochrome |
| Headliner | Outdoor Festival | On Shoulders | LED Wall | Auto | Spectrum |
| Golden Hour | Outdoor Festival | Hands Up | Pyramid | Euphoric | Sunset |
| After Dark | Outdoor Festival | On Shoulders | Pyramid | Laser Tunnel | Midnight |
| Blood Moon | The Void | Hands Up | Eclipse | Blackout | Inferno |
| Ice Palace | Cathedral | Sparse | Monolith | Hypnotic | Ice Blue |
| Acid House | Press Halls | On Shoulders | LED Wall | Laser Tunnel | Acid Green |
| Desert Bloom | Outdoor Festival | Sparse | DJ Booth | Hypnotic | Sunset |
| White Noise | Warehouse | Sparse | Giant Eye | Blackout | Monochrome |
| Prism | Warehouse | Packed | Pyramid | Industrial | Spectrum |
| Midnight Mass | Cathedral | Hands Up | LED Wall | Euphoric | Ultraviolet |
| Stargazer | Outdoor Festival | Packed | Giant Eye | Hypnotic | Midnight |
| One Love | Press Halls | Heart Hands | Monolith | Euphoric | Inferno |
| Open Air | Outdoor Festival | Festival Flags | Monolith | Hypnotic | Midnight |
| Stage Dive | Press Halls | Crowd Surfer | Monolith | Industrial | Amber |
| Afterglow | The Void | Glow Sticks | Eclipse | Industrial | Acid Green |
| Power Surge | Warehouse | Packed | LED Towers | Industrial | Inferno |
| Full Beam | Press Halls | Hands Up | Blinder Banks | Hypnotic | Amber |

Three stages turn the music's frequency bands into light. **LED Towers** fills the columns nearest the DJ with bass and sends the higher notes up the outer pairs. **LED Wall** draws a continuous ridge from bass on the left to treble on the right, framed by a truss and hanging speakers. **Blinder Banks** uses the same left-to-right order across two racks of lamps. The rows light from the bottom up and fade to a warm glow as each note dies away.

The venue supplies the roof and balconies. Choose **Warehouse** for receding steel girders or **Press Halls** for suspended lighting rigs. Either works with every stage.

</details>

The Pyramid stage works in any venue. In Outdoor Festival, the Sunset and Midnight palettes add a skyline, distant tents and flags that move with the music. Golden Hour puts the sun behind the hills. After Dark sweeps cyan and violet beams overhead. A strong kick after a quieter passage or at the start of a 16-beat phrase can launch fireworks, with at least eight seconds between displays.

The five selectors use the prefix `select.mtrxpi_audio_visualiser_rave_` with `venue`, `crowd`, `stage`, `lighting` and `palette`. Edit a part to make a **Custom** mix. **Random** picks a fresh combination and reports the resulting mix. The preset selector recognises named combinations when the saved settings return.

Every show has a crowd, including random mixes and all shuffle modes. Choose **Sparse** for the clearest view of the stage. A saved MQTT crowd value of `"none"` loads as **Sparse**.

- **Auto** lighting follows the music's energy within the current show. It reassesses the rig on every fourth detected kick and returns to Hypnotic in quiet passages.
- **Shuffle mode** (`select.mtrxpi_audio_visualiser_rave_shuffle`) sets the cue for a change. Choosing a preset or editing a part cancels a pending change. Selecting Auto lighting keeps it active across shuffles.
- **Shuffle source** (`select.mtrxpi_audio_visualiser_rave_shuffle_source`) controls what plays next. **Presets** (default) picks a different named show. **Random** generates a combination of parts with a new palette. **Mixed** gives each method a 50% chance on every shuffle.
- **Shuffle now** (`button.mtrxpi_audio_visualiser_rave_shuffle_now`) immediately picks a new show from the selected source, even with automatic shuffle off. It clears any pending change and restarts the shuffle timer without changing the mode. It works while Rave is visible, including behind the clock. Presses during an alert or another style are ignored. For MQTT, send the JSON boolean `true` without retention to `/mtrxpi/audio-visualiser/rave-shuffle-now`.
- **Shuffle timeout** (`number.mtrxpi_audio_visualiser_rave_shuffle_timeout`) sets the maximum wait for a kick in whole seconds from 0 to 120. By default the show changes on the first kick after the cue or after two seconds of active Rave playback, whichever comes first. Set it to 0 to switch immediately.
- **Minimum brightness** (`number.mtrxpi_audio_visualiser_rave_minimum_brightness`) sets the idle light level. The default is 20% so the crowd stays faintly visible. **Beat intensity** (`number.mtrxpi_audio_visualiser_rave_beat_intensity`) controls how strongly the lights and crowd respond. It defaults to 100%. Both sliders run from 0 to 100 and keep their values across presets. The matrix brightness remains independent.

| Shuffle mode | MQTT value | Cue |
| --- | --- | --- |
| Off | `"off"` | Keep the chosen show. |
| Timed | `"timed"` | Three minutes of active Rave playback. Interruptions pause the timer. |
| Track Change | `"track_change"` | A different track ID. The first report sets the starting point. |
| Auto | `"auto"` | Track changes while metadata is available, otherwise three minutes of active playback. |

The Home Assistant Rave track automation publishes a retained JSON object on `/mtrxpi/audio-visualiser/track`. It contains `track`, the SHA-256 fingerprint of the playing Topaz media ID or `null`, and `expires`, a Unix timestamp in seconds. It refreshes every minute during playback and expires after 90 seconds. Pausing and resuming the same song doesn't cue a change. A continuous DJ mix with one track ID counts as one song. Choose Timed for regular changes during a mix.

For MQTT, publish a **non-retained** JSON string such as `"the_ritual"` or `"random"` to `/mtrxpi/audio-visualiser/parameter/rave-preset`. The controller retains the individual choices so reconnecting restores the same composition. Send direct edits as retained JSON to the same topic prefix with the control name in kebab case, for example `"laser_tunnel"` on `/mtrxpi/audio-visualiser/parameter/rave-lighting`, `"auto"` on `/mtrxpi/audio-visualiser/parameter/rave-shuffle` or `15` on `/mtrxpi/audio-visualiser/parameter/rave-minimum-brightness`. Use `"presets"`, `"random"` or `"mixed"` on `/mtrxpi/audio-visualiser/parameter/rave-shuffle-source` and an integer on `/mtrxpi/audio-visualiser/parameter/rave-shuffle-timeout`. Boolean shuffle commands select Timed for `true` and Off for `false`. Read each effective value on the corresponding `/state` topic.

### Raining Grid

Home Assistant updates the rain chance over MQTT to match the local weather.

With plants enabled, drops feed new growth. When rainfall falls below the configured threshold, the plants die back.

#### Parameters

| Name | Description |
|------|-------------|
| `rain_chance` | The chance of rain, between 0 and 100 |
| `rain_speed` | The time period between rain cells, in ticks |
| `splash_speed` | The time period between rain cells, in ticks |
| `plant_limit` | The maximum number of plants on the grid |
| `plant_growth_chance` | The chance of a plant growing when rain hits the bottom/the end of a plant, between 0 and 100 |
| `distance_between_plants` | The distance between plants, in cells |
| `plant_decay_propagation_speed` | The speed at which a plant decays, in ticks |
| `leaf_growth_chance` | The chance of a leaf growing in a valid location on any given tick, between 0 and 100 |

### Snake

Snake is an autonomous cellular automaton. Once queued, it finds paths to apples, grows a segment for each apple and occasionally takes a random turn. The crown and High Score sensor show the best round for the selected Score Scope. Session keeps the best until Snake is removed or the controller restarts. Notifications and automatic restarts between rounds preserve it. All Time uses the record retained by MQTT across sessions and controller restarts. If the snake gets trapped or fills the board, the result stays on screen for two seconds and the next round starts automatically.

On MtrxPi, send `{"id":"snake","priority":3}` to `/mtrxpi/matrix/queue-content` to start the simulation. Send `{"id":"snake","priority":null}` to remove it. Give door and bell notifications lower numeric priorities, for example 1 and 2. Notifications interrupt Snake immediately. The board, movement, food and restart clocks pause until the same frame returns.

Home Assistant discovers seven controls and three sensors on the MtrxPi device. Snake Length counts occupied cells and Food Count shows apples on the board. Width Pixels sets the size of each segment from 2 to 6 pixels. Changing width starts a fresh round on a resized board. Intelligence sets the percentage of ordinary moves that follow a shortest route to food. At 0% the snake wanders among legal moves. At 99% it plans every move except for discretionary turns set by Turn Chance. Selecting 100% starts a fresh round with guaranteed full-board play. It ignores random turns, follows a loop and takes shortcuts that preserve the order of the body without skipping apples. On an odd-sized board it reserves one corner for the last apple. Returning to a lower setting continues the current round with ordinary steering.

Snake Speed and Food Generation Freq set the ticks between moves and extra apples. Lower values are faster. The defaults are 10 and 100 ticks at 100 ticks per second. Up to three apples can be on the board. Eating the last apple immediately places another if space remains. Turn Chance sets the probability of a random turn on each move once Turn Cooldown has elapsed. The cooldown starts at the beginning of the round and after each turn. It defaults to 16 ticks of visible play. Food and obstacle avoidance can prompt a turn at any time.

For a desktop preview run `make snake` from the repository root with the [development dependencies](#development) and open [the emulator](http://localhost:8888). The simulation starts automatically and uses a disconnected MQTT client.

### Sorting Algorithms

Each panel starts with the same shuffle of 64 bars. The clips are retimed to finish together so you can compare the moves. Watch Pancake flip a whole section while Bubble swaps just two neighbours.

![Ten sorting algorithms build identical staircases from the same shuffled bars](readme/sorting/together.gif)

<details>
<summary>Open an individual sort and see what to watch for</summary>

| Algorithm | What to watch for |
| --- | --- |
| [Bubble](readme/sorting/bubblesort.gif) | Each sweep leaves a tall bar at the right edge of the unsorted region. |
| [Odd-even](readme/sorting/odd-even-sort.gif) | Pairs swap in staggered waves as the starting position alternates. |
| [Cocktail shaker](readme/sorting/cocktail-shaker-sort.gif) | A sweep to the right is followed by a sweep back to the left. |
| [Gnome](readme/sorting/gnome-sort.gif) | A bar walks back through its neighbours until it fits. |
| [Binary insertion](readme/sorting/binary-insertion-sort.gif) | A new bar slots into the growing staircase on the left. |
| [Comb](readme/sorting/comb-sort.gif) | Long-distance swaps give way to shorter ones as the gap shrinks. |
| [Pancake](readme/sorting/pancake-sort.gif) | A flip reverses every bar from the left edge to the chosen position. |
| [Stooge](readme/sorting/stooge-sort.gif) | The first and last two thirds take turns, with a third pass over the first section. |
| [Slow](readme/sorting/slow-sort.gif) | Each half gets sorted before a shorter section is sorted again. |
| [Timsort](readme/sorting/timsort.gif) | Neighbouring staircases merge in blocks that double in size on each pass. |

</details>

#### Parameters

| Name | Description |
|------|-------------|
| `algorithm` | The algorithm to use |
| `completion_display_time` | The time to display the sorted array for, in seconds |
| `iterations` | The number of iterations to run the sorting algorithm for before expiring the content |
| `randomize_algorithm` | Whether to randomize the algorithm on each iteration |

## Prusa print preview

Choose **Current Print View** (`select.mtrxpi_current_print_view`) on the MtrxPi device in Home Assistant. Both views use the current job’s verified G-code. Switching views reuses the cached model and preserves the print’s progress. Pausing freezes either view. A new print, cancellation, failure or printer disconnect clears the scene.

- **Live Print Bed** (default) builds the part on a 64×64 gridded bed. The amber strip tracks the fraction of G-code read. The carriage moves along the X rail, the plate carries the part in Y and the rail rises with the deposited layer. A matching `PrintDone` event and final job report park the head, turn the strip green and show the finished part rotating in place for two turns.
- **Spinning Model** shows the complete part against a transparent background, turning once every four seconds throughout the print and the brief completion display. Switching back to **Live Print Bed** shows the latest confirmed build stage.

Direct MQTT clients can publish the retained JSON string `"live_print_bed"` or `"spinning_model"` to `/mtrxpi/current-print/parameter/view`. Read the effective choice from `/mtrxpi/current-print/parameter/view/state`.

`print_preview.service` follows OctoPrint MQTT events and checks the job on startup, reconnect, every 30 seconds while idle and every three seconds during a print. It matches the local path, size and file date against OctoPrint storage and checks the downloaded byte count. If a matching `PrintDone` arrives before the final counters, the service checks once a second for up to six seconds. The final byte offset and print duration must both agree before the completion animation starts.

A low-priority worker parses the file once and rasterises up to 1,024 stages of linear PrusaSlicer model extrusion. The worker records extrusion endpoints and the starts of separate passes with their file offsets and estimated times. It derives those times from move lengths and the G-code feed rates, including travel and retraction time.

**Live Print Bed** prepares up to nine seconds of upcoming motion at the selected frame rate. It reuses overlapping frames and gently adjusts playback speed when OctoPrint reports a new file position. The animation can run slightly ahead of or behind the printer because acceleration and firmware buffering affect the actual timing. The amber strip always follows confirmed file progress. A missing position, unverified file or unsupported toolpath keeps the preview hidden. The active display lease expires after nine seconds without confirmation.

Put `OCTOPRINT_URL` (the private instance base URL) and `OCTOPRINT_API_KEY` in the Pi checkout's ignored, owner-readable `.env.preview`. Use a dedicated OctoPrint account with status, file-list and file-download permissions. HTTPS requires a trusted certificate. MQTT uses the existing broker settings in `.env`. The listener needs read access to `octoPrint/event/+` and write access to `/mtrxpi/current-print/state` and `/mtrxpi/current-print/image`. The listener spools G-code privately under `/var/cache/mtrxpi-print-preview` and removes it after rendering. The controller consumes the retained state and reads the matching run’s frame data under `/run/mtrxpi-print-preview` through its `daemon` group. The release installer builds the C rasterizer and installs the systemd unit. Release deployment enables and starts the companion when `.env.preview` is present. Check it with `journalctl -u print_preview.service`.

Home Assistant discovers `image.mtrxpi_current_print` on the MtrxPi device. Its retained MQTT payload shows the slicer thumbnail, then the full 64×64 grayscale GIF, and a blank frame when the print ends. The matrix applies its colour and size settings locally.

Both views use `current-print` at priority 4. In **Spinning Model**, or while the preview is hidden or loading, `print-progress` can show a separate bottom row at the same priority. This row uses elapsed time divided by elapsed plus estimated remaining time, falling back to file progress when the ETA is unavailable. Use `switch.mtrxpi_print_progress_enabled` to control the separate row. The clock and rain can overlay the preview. Door and bell alerts take priority, and the display resumes at the latest confirmed progress.

Use Home Assistant’s **Current Print Size** slider to scale the whole scene and **Prusa Preview Colour** to tint the filament or switch the preview off. Direct MQTT clients can send a comma-separated RGB triplet such as `255,128,0` to `prusa/preview/colour/set`. The controller prepares the selected palette and size off the display loop.

**Current Print Frame Rate** (`number.mtrxpi_current_print_frame_rate`) controls printhead and bed motion from 1 to 60 fps, with a default of 16. Publish a retained integer such as `24` to `/mtrxpi/current-print/parameter/frame-rate` and read the effective value from `/mtrxpi/current-print/parameter/frame-rate/state`. A change takes effect when the next progress report extends the preview. Higher rates prepare more frames locally. The three-second OctoPrint checks and the finished model’s rotation speed stay the same.

## Deployment

Published stable releases deploy to `pi@10.0.0.51` from the shared CC runner through the [LAN deployment SSH action](https://github.com/worganisation/github-config-files/tree/0b7ce9549e48edc9a4057ef9bd46acea5d2a6850/actions/lan-ssh). The `production-deploy` environment requires the `DEPLOY_SSH_PRIVATE_KEY` secret and `DEPLOY_SSH_KNOWN_HOSTS` variable containing the independently verified host key for `10.0.0.51`. The matching public key must be authorized for `pi`, and the runner firewall must allow SSH to that address.

The Pi checkout is `/home/pi/led-matrix-controller`, with its `.env` file, `uv`, GNU Make, a C++ compiler, Python 3.11 development headers, and Cython available. The deployment user needs non-interactive sudo access to install the systemd units, reload systemd, and restart the matrix and installed audio processor services.

The workflow fetches and runs `scripts/deploy-release.sh` from the selected release tag, so the deployment entrypoint is available even when the Pi has an older checkout. The same operation is available locally as `make deploy TAG=<tag>`. This rejects dirty checkouts and tags outside `origin/main` or without the deployment entrypoint, checks out the release in detached HEAD, installs locked runtime dependencies and the pinned native matrix bindings, installs systemd units, and restarts the matrix plus the audio processor when its unit is installed. Untracked submodule build outputs are preserved and do not block deployment; tracked submodule changes still block it. Runtime dependency sync preserves the separately installed native bindings. Each restarted service must keep the same process alive for ten seconds.

To redeploy a published stable release containing the deployment script, run **Actions → Deploy MtrxPi Release → Run workflow** from `main` and enter its tag. Deployments to mtrxpi are serialized, and prereleases are excluded. A failed installation or health check fails the deployment; inspect the job output and service journal before retrying.

When rolling mtrxpi back to a tag that omits `print_preview.service`, prepare the Pi before running the deployment workflow.

1. In the Pi checkout, add `/.env.preview` on its own line to the file named by `git rev-parse --git-path info/exclude`. This keeps the private configuration in place and the checkout clean across tag switches.
2. Run `sudo systemctl disable --now print_preview.service`. Verify that `systemctl is-active print_preview.service` reports `inactive` and `systemctl is-enabled print_preview.service` reports `disabled`. Both queries return nonzero for these expected states.
3. Deploy the older tag. Verify `git check-ignore -v .env.preview` still reports a matching rule and `git status --porcelain --ignore-submodules=untracked` is empty before the next deployment.

## Development

[![CodSpeed Badge](https://img.shields.io/endpoint?url=https://codspeed.io/badge.json)](https://codspeed.io/worgarside/led-matrix-controller)

Use Python 3.11 and install the locked dependencies with `uv sync --locked`. PyAudio needs PortAudio development headers (`portaudio19-dev` on Debian). The Python and NumPy versions match the Pi deployment; dependency upgrades must retain compatibility with its native matrix bindings.

`make run` starts the controller on the Pi. `make vscode-shortcut-1` starts the controller with the desktop matrix emulator; both use `led_matrix_controller/main.py`. The `rain` target is an alias for `run`, and content selection comes from MQTT.

Unit tests and CodSpeed benchmarks have separate workflows. Both install native dependencies in a container. Unit tests exclude benchmarks. CodSpeed runs only `tests/benchmark`, without coverage or parallel test workers.

Home Assistant discovers the matrix controls and sensors on the MtrxPi device. Enable MQTT discovery with the default `homeassistant/` prefix and birth topic. The controller publishes retained configurations on each broker connection and when Home Assistant announces `online` on `homeassistant/status`. Settings have stable `mtrxpi_<content>_<setting>` unique IDs and default entity IDs. The controller reads retained commands from the setting topics and reports actual values separately under each topic’s `/state` suffix. This preserves saved commands across reconnects.

Use `number.mtrxpi_matrix_brightness` to set brightness from 1% to 100%. The current content sensor reports the displayed ID and its attributes. The content queue sensor reports the number of waiting requests and exposes them by priority in its `queue` attribute. The audio processor publishes the retained value for `sensor.mtrxpi_audio_processor_max_magnitude` while it processes audio.

## Frame tracing

The deployed display controller sends sampled frame traces to Alloy at `http://10.0.0.110:4318/v1/traces`. The release installer loads this default from `led_matrix_controller.service`. The controller’s `.env` can override `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` with a different receiver URL. To disable export on this Pi, remove the endpoint from `.env` and set `UnsetEnvironment=OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` in a `[Service]` drop-in. Direct development runs require an explicit endpoint to enable export. [Private collector and routing](https://github.com/worganisation/infrastructure/blob/main/docs/observability.md#local-application-traces)

In Grafana Explore, select **Application traces** and run `{ resource.service.name = "led-matrix-controller" && name = "matrix.frame" }`. The controller samples the first active frame and at most one active frame every 30 seconds thereafter. It also records each attempt to blank the panel. An idle display can go hours without a frame. The existing MQTT render-progress heartbeat continues during rendering.

Filter on `span.matrix.frame.kind` for `dynamic`, `prepared`, or `blank`. A dynamic trace starts when the renderer requests the content pixels. Its events mark completion of image preparation, upload to the canvas, and the blocking VSync swap. Compare adjacent event timestamps to isolate panel upload cost. Prepared frames mark canvas selection and VSync; blank frames mark canvas clearing and VSync. A successful swap confirms the driver returned, while a physical display fault still requires observation of the panel.
