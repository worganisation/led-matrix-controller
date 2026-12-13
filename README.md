# LED Matrix Controller

[![CodSpeed Badge](https://img.shields.io/endpoint?url=https://codspeed.io/badge.json)](https://codspeed.io/worgarside/led-matrix-controller)

This service is intended to be run on a Raspberry Pi and receives messages from a MQTT broker to control an LED matrix. I currently control my matrix from [Home Assistant](https://github.com/worgarside/home-assistant).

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

Use Python 3.11 and install the locked dependencies with `uv sync --locked`. PyAudio needs PortAudio development headers (`portaudio19-dev` on Debian). The Python and NumPy versions match the Pi deployment; dependency upgrades must retain compatibility with its native matrix bindings.

`make run` starts the controller on the Pi. `make vscode-shortcut-1` starts the controller with the desktop matrix emulator; both use `led_matrix_controller/main.py`. The `rain` target is an alias for `run`, and content selection comes from MQTT.

Unit tests and CodSpeed benchmarks have separate repository-owned workflows. Both install native dependencies in a Python 3.11 container. Unit tests exclude benchmarks; CodSpeed runs only `tests/benchmark`, without coverage or parallel test workers.

Home Assistant discovers the controller’s numeric, enum, boolean and text content settings through retained MQTT configurations under `homeassistant/`. The controller publishes these on broker connection and reconnection, and when Home Assistant announces `online` on `homeassistant/status`. Settings share the MtrxPi device and use stable `mtrxpi_<content>_<setting>` unique IDs and default entity IDs. Retained commands use the setting topics, while actual values are published separately under each topic’s `/state` suffix in the control’s units. Discovery publishes current state alongside configuration, and accepted commands, completed transitions and programmatic changes refresh it without feeding state back into command processing. Connecting preserves saved commands. Home Assistant’s MQTT integration must have discovery enabled with its default prefix and birth topic.

## Frame tracing

The deployed display controller sends sampled frame traces to Alloy at `http://10.0.0.110:4318/v1/traces`. The release installer loads this default from `led_matrix_controller.service`. The controller’s `.env` can override `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` with a different receiver URL. To disable export on this Pi, remove the endpoint from `.env` and set `UnsetEnvironment=OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` in a `[Service]` drop-in. Direct development runs require an explicit endpoint to enable export. [Private collector and routing](https://github.com/worganisation/infrastructure/blob/main/docs/observability.md#local-application-traces)

In Grafana Explore, select **Application traces** and run `{ resource.service.name = "led-matrix-controller" && name = "matrix.frame" }`. The controller samples the first active frame and at most one active frame every 30 seconds thereafter. It also records each attempt to blank the panel. An idle display can go hours without a frame. The existing MQTT render-progress heartbeat continues during rendering.

Filter on `span.matrix.frame.kind` for `dynamic`, `prepared`, or `blank`. A dynamic trace starts when the renderer requests the content pixels. Its events mark completion of image preparation, upload to the canvas, and the blocking VSync swap. Compare adjacent event timestamps to isolate panel upload cost. Prepared frames mark canvas selection and VSync; blank frames mark canvas clearing and VSync. A successful swap confirms the driver returned, while a physical display fault still requires observation of the panel.


## Content

All content has the following parameters:

### Clock

Literally just a clock.

| ![Clock](./readme/clock.gif) |
|-----------------------------|
| *The clock, with a demonstration of the position/scale parameters being modified* |

#### Parameters

| Name | Description |
|------|-------------|
| `scale` | Scale of the clock, can only be 1 or 2 |
| `x_pos` | X position of the content |
| `y_pos` | Y position of the content |

### Raining Grid

A cellular automata that simulates the current rainfall. My Home Assistant instance sends messages to the Pi via MQTT to update the rain chance parameter.

It can also display a plant growth simulation, where the plants grow according to a Home Assistant-controlled configuration and decay back to nothing when the rain drops below a given threshold.

| ![Raining Grid](./readme/raining-grid.gif) |
|--------------------------------------------|
| *The raining grid simulation (in real time)* |

| ![Raining Grid with Plants](./readme/raining-grid-plants.gif) |
|--------------------------------------------|
| *The raining grid simulation with plants (in 8x speed)* |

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


### Sorting Algorithms

A visualisation of a number of sorting algorithms.

| ![Sorting Algorithms](./readme/sorting-algorithms.gif) |
|-------------------------------------------------------|
| *A random selection of the sorting algorithms* |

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
- **Spinning Model** shows the complete part on black, turning once every four seconds throughout the print and the brief completion display. Switching back to **Live Print Bed** shows the latest confirmed build stage.

Direct MQTT clients can publish the retained JSON string `"live_print_bed"` or `"spinning_model"` to `/mtrxpi/current-print/parameter/view`. Read the effective choice from `/mtrxpi/current-print/parameter/view/state`.

`print_preview.service` follows OctoPrint MQTT events and checks the job on startup, reconnect, every 30 seconds while idle and every three seconds during a print. It matches the local path, size and file date against OctoPrint storage and checks the downloaded byte count. If a matching `PrintDone` arrives before the final counters, the service checks once a second for up to six seconds. The final byte offset and print duration must both agree before the completion animation starts.

A low-priority worker parses the file once and rasterises up to 1,024 stages of linear PrusaSlicer model extrusion. The worker records extrusion endpoints and the starts of separate passes with their file offsets and estimated times. It derives those times from move lengths and the G-code feed rates, including travel and retraction time.

**Live Print Bed** prepares up to nine seconds of upcoming motion at the selected frame rate. It reuses overlapping frames and gently adjusts playback speed when OctoPrint reports a new file position. The animation can run slightly ahead of or behind the printer because acceleration and firmware buffering affect the actual timing. The amber strip always follows confirmed file progress. A missing position, unverified file or unsupported toolpath keeps the preview hidden. The active display lease expires after nine seconds without confirmation.

Put `OCTOPRINT_URL` (the private instance base URL) and `OCTOPRINT_API_KEY` in the Pi checkout's ignored, owner-readable `.env.preview`. Use a dedicated OctoPrint account with status, file-list and file-download permissions. HTTPS requires a trusted certificate. MQTT uses the existing broker settings in `.env`. The listener needs read access to `octoPrint/event/+` and write access to `/mtrxpi/current-print/state` and `/mtrxpi/current-print/image`. The listener spools G-code privately under `/var/cache/mtrxpi-print-preview` and removes it after rendering. The controller consumes the retained state and reads the matching run’s frame data under `/run/mtrxpi-print-preview` through its `daemon` group. The release installer builds the C rasterizer and installs the systemd unit. Release deployment enables and starts the companion when `.env.preview` is present. Check it with `journalctl -u print_preview.service`.

Home Assistant discovers `image.mtrxpi_current_print` on the MtrxPi device. Its retained MQTT payload shows the slicer thumbnail, then the full 64×64 grayscale GIF, and a blank frame when the print ends. The matrix applies its colour and size settings locally.

Both views use `current-print` at priority 4. In **Spinning Model**, or while the preview is hidden or loading, `print-progress` can show a separate bottom row at the same priority. This row uses elapsed time divided by elapsed plus estimated remaining time, falling back to file progress when the ETA is unavailable. Use `switch.mtrxpi_print_progress_enabled` to control the separate row. The clock and rain can overlay the preview. Door and bell alerts take priority, and the display resumes at the latest confirmed progress.

Use Home Assistant’s **Current Print Size** slider to scale the whole scene and **Prusa Preview Colour** to tint the filament or switch the preview off. Direct MQTT clients can send a comma-separated RGB triplet such as `255,128,0` to `prusa/preview/colour/set`. The controller prepares the selected palette and size off the display loop.

**Current Print Frame Rate** (`number.mtrxpi_current_print_frame_rate`) controls printhead and bed motion from 1 to 60 fps, with a default of 16. Publish a retained integer such as `24` to `/mtrxpi/current-print/parameter/frame-rate` and read the effective value from `/mtrxpi/current-print/parameter/frame-rate/state`. A change takes effect when the next progress report extends the preview. Higher rates prepare more frames locally. The three-second OctoPrint checks and the finished model’s rotation speed stay the same.
