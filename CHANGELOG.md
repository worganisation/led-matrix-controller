# CHANGELOG

<!-- version list -->

## v1.18.1 (2026-12-19)

### Bug Fixes

- Draw the left printer upright behind the live print
  ([#607](https://github.com/worganisation/led-matrix-controller/pull/607),
  [`1c00b04`](https://github.com/worganisation/led-matrix-controller/commit/1c00b04c6a3114d8a1fc8628b4a99aed7a54bb3f))


## v1.18.0 (2026-12-17)

### Bug Fixes

- Keep empty Current Print pixels unlit
  ([#606](https://github.com/worganisation/led-matrix-controller/pull/606),
  [`404108f`](https://github.com/worganisation/led-matrix-controller/commit/404108f1dc45d102b86c9e2411f3c2e8095be5d3))

### Chores

- **deps**: Update dependency pytest-codspeed to >=5.1.0,<5.2.0
  ([#601](https://github.com/worganisation/led-matrix-controller/pull/601),
  [`1875c11`](https://github.com/worganisation/led-matrix-controller/commit/1875c116dc70635db2acad53e5c5d0426c0bb7a2))

### Documentation

- Show how to design and preview audio scenes at 64x64
  ([#602](https://github.com/worganisation/led-matrix-controller/pull/602),
  [`39ddd28`](https://github.com/worganisation/led-matrix-controller/commit/39ddd285da90b600103444b52e990591814cab83))

### Features

- Add a Shuffle now button for Rave in Home Assistant
  ([#603](https://github.com/worganisation/led-matrix-controller/pull/603),
  [`c209f87`](https://github.com/worganisation/led-matrix-controller/commit/c209f8784f9a567d7c78fbcafe06353255df4f8c))

- Build the Rave equaliser into towers, a video wall and blinder banks
  ([#605](https://github.com/worganisation/led-matrix-controller/pull/605),
  [`8cdf5b3`](https://github.com/worganisation/led-matrix-controller/commit/8cdf5b316b818d670687116ae7193b71e26988cc))

- Keep a crowd in every Rave show and add four audience styles
  ([#600](https://github.com/worganisation/led-matrix-controller/pull/600),
  [`71ff1c0`](https://github.com/worganisation/led-matrix-controller/commit/71ff1c071cefd038126bc84749afa6ab337d08d0))

- Switch clock layouts automatically for Rave and Godzilla vs Kong
  ([#599](https://github.com/worganisation/led-matrix-controller/pull/599),
  [`860884b`](https://github.com/worganisation/led-matrix-controller/commit/860884b151577b489a33290b789893aaedaa379f))


## v1.17.0 (2026-12-14)

### Features

- Choose the Rave shuffle source and maximum wait for a kick
  ([#598](https://github.com/worganisation/led-matrix-controller/pull/598),
  [`54c013c`](https://github.com/worganisation/led-matrix-controller/commit/54c013c13d84861731858a86674d8c46b70be047))


## v1.16.0 (2026-12-14)

### Bug Fixes

- Bind the Rave payload type to its parameter setting
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Confirm print completion across polls and refresh resumed progress
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Count food cells rather than coordinate elements
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Keep delayed MQTT snapshots from replacing resumed print layers
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Keep delayed MQTT snapshots from replacing resumed print layers
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Keep the print bed moving when high frame rates overlap progress reports
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Let a waiting bell preempt a reselected animation
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Preload audio artwork before the matrix drops privileges
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Prepare a rolling print preview from G-code feed rates
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Preserve Snake cancellation and validate autonomous timing
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Project the printer and part together and follow real extrusion moves
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Reject boolean MQTT commands before numeric setting coercion
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Reject boolean MQTT commands before numeric setting coercion
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Reject boolean MQTT commands before numeric setting coercion
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Reject boolean MQTT commands before numeric setting coercion
  ([#591](https://github.com/worganisation/led-matrix-controller/pull/591),
  [`f8c9a04`](https://github.com/worganisation/led-matrix-controller/commit/f8c9a04636e353bca358f29a85f3dda7280446b3))

- Retain short turns and full infill passes on long print jobs
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Retain the highest score when MQTT recovery overlaps play
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Scale down the Kaiju Clash rivals while keeping their punch reach
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Serialise Rave edits and keep retained shows consistent
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Share read-only FFT frames and reopen capture on activation
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Show available Now Playing artwork and expire unusable covers
  ([#592](https://github.com/worganisation/led-matrix-controller/pull/592),
  [`37dc53e`](https://github.com/worganisation/led-matrix-controller/commit/37dc53e8c1f5d54590658a04f707031255e6ee45))

- Show real London time on Big Ben in London Drive
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Soften the Kaiju Clash sunset behind the monsters
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Type optional clock masks and verify retained brightness
  ([#591](https://github.com/worganisation/led-matrix-controller/pull/591),
  [`f8c9a04`](https://github.com/worganisation/led-matrix-controller/commit/f8c9a04636e353bca358f29a85f3dda7280446b3))

- Use the controller hostname format for Snake counters
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Widen the gap between the Kaiju Clash rivals by four pixels
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Yield to waiting content when a combined layer finishes
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

### Chores

- Remove logs ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Sync shared configuration from github-config-files 0.14.7
  ([#586](https://github.com/worganisation/led-matrix-controller/pull/586),
  [`7e722c5`](https://github.com/worganisation/led-matrix-controller/commit/7e722c5abfe9bedc054aa5813bfd17a7d19e079b))

- Synced file(s) with worganisation/github-config-files
  ([#586](https://github.com/worganisation/led-matrix-controller/pull/586),
  [`7e722c5`](https://github.com/worganisation/led-matrix-controller/commit/7e722c5abfe9bedc054aa5813bfd17a7d19e079b))

- **deps**: Update astral-sh/setup-uv action to v10.4.2
  ([#587](https://github.com/worganisation/led-matrix-controller/pull/587),
  [`6561161`](https://github.com/worganisation/led-matrix-controller/commit/656116103fae888c6562d5c81c799f21b80bac89))

### Code Style

- Fixes from prek hooks ([#592](https://github.com/worganisation/led-matrix-controller/pull/592),
  [`37dc53e`](https://github.com/worganisation/led-matrix-controller/commit/37dc53e8c1f5d54590658a04f707031255e6ee45))

- Fixes from prek hooks ([#586](https://github.com/worganisation/led-matrix-controller/pull/586),
  [`7e722c5`](https://github.com/worganisation/led-matrix-controller/commit/7e722c5abfe9bedc054aa5813bfd17a7d19e079b))

### Features

- Add Bass Jelly to the audio visualiser
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Add eight beat-driven audio visualisations
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Add eight beat-driven routines to Dancing Aliens
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Add eight more Rave presets for the crowd and stage lights
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Add Kaiju Clash to the audio visualiser
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Add London Drive to the audio visualiser
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Add London Drive, Rave and ten more audio-reactive scenes
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Bring Golden Hour and After Dark to the Rave festival stage
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Build a composable Rave audio visualiser with seven presets
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Build the current OctoPrint job on the matrix print bed
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Configure Snake width, planning and record scope with a clean result screen
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Control the print bed frame rate through MQTT
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Discover matrix brightness, display status and audio peak over MQTT
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Discover Snake controls and counters via MQTT
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Give the Kaiju Clash rivals moving jaws and glowing back plates
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Guarantee full-board Snake wins at maximum intelligence
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Rotate four classic moves into Dancing Aliens on the beat
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Run autonomous Snake and discover all matrix entities over MQTT
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Select the live print bed or spinning model over MQTT
  ([#589](https://github.com/worganisation/led-matrix-controller/pull/589),
  [`bd1b35d`](https://github.com/worganisation/led-matrix-controller/commit/bd1b35db6be60901b365b3d34419f03f14cab3a4))

- Set independent brightness for visible clock characters
  ([#591](https://github.com/worganisation/led-matrix-controller/pull/591),
  [`f8c9a04`](https://github.com/worganisation/led-matrix-controller/commit/f8c9a04636e353bca358f29a85f3dda7280446b3))

- Show Godzilla vs Kong in Home Assistant and keep the MQTT value
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Shuffle Rave on the first kick after a track change
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Shuffle six oncoming vehicles through London Drive
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Tune Dancing Aliens with a Grooviness slider
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Turn the Kaiju Clash skyline into a ten-band equaliser
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

### Refactoring

- Use godzilla_vs_kong throughout the audio visualiser
  ([#588](https://github.com/worganisation/led-matrix-controller/pull/588),
  [`f7afdbe`](https://github.com/worganisation/led-matrix-controller/commit/f7afdbed4663499aa7d730ae1f965b7cfc3ca030))

- Use shared MQTT numeric validation for Snake
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

### Testing

- Check the winning Snake board before advancing to the next round
  ([#416](https://github.com/worganisation/led-matrix-controller/pull/416),
  [`10c0c80`](https://github.com/worganisation/led-matrix-controller/commit/10c0c8052e5bea92b6f0a3f75e5c46873b6c9890))

- Compare rendered artwork pixels by value
  ([#592](https://github.com/worganisation/led-matrix-controller/pull/592),
  [`37dc53e`](https://github.com/worganisation/led-matrix-controller/commit/37dc53e8c1f5d54590658a04f707031255e6ee45))


## v1.15.0 (2026-12-05)

### Bug Fixes

- Base print progress on OctoPrint remaining time
  ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))

- Isolate each print download and document preview rollback
  ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))

- Share preview images with the display and spool G-code on disk
  ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))

### Chores

- Sync shared configuration from github-config-files 0.14.6
  ([#584](https://github.com/worganisation/led-matrix-controller/pull/584),
  [`0579d14`](https://github.com/worganisation/led-matrix-controller/commit/0579d1480a5a4e84ada45f7438646d60f43ea6b3))

- Synced file(s) with worganisation/github-config-files
  ([#584](https://github.com/worganisation/led-matrix-controller/pull/584),
  [`0579d14`](https://github.com/worganisation/led-matrix-controller/commit/0579d1480a5a4e84ada45f7438646d60f43ea6b3))

- **deps**: Update dependency pytest-codspeed to v5
  ([#580](https://github.com/worganisation/led-matrix-controller/pull/580),
  [`ae6bfe1`](https://github.com/worganisation/led-matrix-controller/commit/ae6bfe16280c719969a91b86748f8d7f01416ca7))

- **deps**: Update dependency pytest-cov to v7
  ([#581](https://github.com/worganisation/led-matrix-controller/pull/581),
  [`57485a1`](https://github.com/worganisation/led-matrix-controller/commit/57485a154d10e86b92355a0431957b4027c40576))

- **deps**: Update github actions
  ([#576](https://github.com/worganisation/led-matrix-controller/pull/576),
  [`3037af3`](https://github.com/worganisation/led-matrix-controller/commit/3037af32913c6eec67ae97a1ca80b2700da598e8))

- **sync**: Pin github-config-files workflows to 0.14.4
  ([#583](https://github.com/worganisation/led-matrix-controller/pull/583),
  [`1b01f06`](https://github.com/worganisation/led-matrix-controller/commit/1b01f06f1d06eb89b809fabbf850cb99c4d48a37))

### Code Style

- Fixes from prek hooks ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))

- Fixes from prek hooks ([#580](https://github.com/worganisation/led-matrix-controller/pull/580),
  [`ae6bfe1`](https://github.com/worganisation/led-matrix-controller/commit/ae6bfe16280c719969a91b86748f8d7f01416ca7))

- Fixes from prek hooks ([#584](https://github.com/worganisation/led-matrix-controller/pull/584),
  [`0579d14`](https://github.com/worganisation/led-matrix-controller/commit/0579d1480a5a4e84ada45f7438646d60f43ea6b3))

- Fixes from prek hooks ([#583](https://github.com/worganisation/led-matrix-controller/pull/583),
  [`1b01f06`](https://github.com/worganisation/led-matrix-controller/commit/1b01f06f1d06eb89b809fabbf850cb99c4d48a37))

### Documentation

- Preserve preview credentials across rollback and redeploy
  ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))

### Features

- Discover the current print GIF as an MQTT image
  ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))

- Display local OctoPrint turntables on the matrix
  ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))

- Display print progress as an independent matrix layer
  ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))

- Layer rain over the print preview
  ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))

### Testing

- Import image topic from its defining module
  ([#585](https://github.com/worganisation/led-matrix-controller/pull/585),
  [`840932a`](https://github.com/worganisation/led-matrix-controller/commit/840932a33cfb2cd5dbaa348821ae46b09c2e2421))


## v1.14.0 (2026-11-29)

### Bug Fixes

- Bound the artwork draw origin on every frame
  ([#367](https://github.com/worganisation/led-matrix-controller/pull/367),
  [`52fb271`](https://github.com/worganisation/led-matrix-controller/commit/52fb271e5fa0815b3e2f36430176131a22154b3f))

- Keep the idle matrix blank on brightness changes
  ([#566](https://github.com/worganisation/led-matrix-controller/pull/566),
  [`ffea734`](https://github.com/worganisation/led-matrix-controller/commit/ffea73489b6fa3b819334f9d8b33c92465b20fe3))

- **ci**: Use the supported Python 3.11 image
  ([#561](https://github.com/worganisation/led-matrix-controller/pull/561),
  [`b93989f`](https://github.com/worganisation/led-matrix-controller/commit/b93989f19c783e8f518df3428aaa9485b1970b61))

- **deps**: Update dependency pillow to v12 [security]
  ([#539](https://github.com/worganisation/led-matrix-controller/pull/539),
  [`9c8ae22`](https://github.com/worganisation/led-matrix-controller/commit/9c8ae226c2d72ac78bf93e435df8969a4a02fa76))

- **types**: Use the typed emulator imports
  ([#559](https://github.com/worganisation/led-matrix-controller/pull/559),
  [`e7aa5c5`](https://github.com/worganisation/led-matrix-controller/commit/e7aa5c588165582dc42ac2cf649e19e448b55d48))

### Chores

- Sync GCF 0.11.1 workflows
  ([#565](https://github.com/worganisation/led-matrix-controller/pull/565),
  [`166ef9d`](https://github.com/worganisation/led-matrix-controller/commit/166ef9d32953c1119cd998c77b87d82b840eb761))

- **deps**: Bump the uv-security-dependencies group across 1 directory with 2 updates
  ([#557](https://github.com/worganisation/led-matrix-controller/pull/557),
  [`acc6996`](https://github.com/worganisation/led-matrix-controller/commit/acc699673a5eb669435177c639f5a9915a754967))

- **deps**: Update dependency certifi to v2026.10.18 [security]
  ([#562](https://github.com/worganisation/led-matrix-controller/pull/562),
  [`a47f0b2`](https://github.com/worganisation/led-matrix-controller/commit/a47f0b25505cd2ece3df86b6deea01da14016353))

- **deps**: Update dependency rgbmatrixemulator to >=0.20.0,<0.21.0
  ([#559](https://github.com/worganisation/led-matrix-controller/pull/559),
  [`e7aa5c5`](https://github.com/worganisation/led-matrix-controller/commit/e7aa5c588165582dc42ac2cf649e19e448b55d48))

- **deps**: Update dependency tornado to v6.6.1 [security]
  ([#563](https://github.com/worganisation/led-matrix-controller/pull/563),
  [`e3137fc`](https://github.com/worganisation/led-matrix-controller/commit/e3137fc430a370c41c34a28cd537a1a968fed330))

- **deps**: Update github actions
  ([#561](https://github.com/worganisation/led-matrix-controller/pull/561),
  [`b93989f`](https://github.com/worganisation/led-matrix-controller/commit/b93989f19c783e8f518df3428aaa9485b1970b61))

- **sync**: Pin github-config-files workflows to 0.11.0
  ([#564](https://github.com/worganisation/led-matrix-controller/pull/564),
  [`045ce1e`](https://github.com/worganisation/led-matrix-controller/commit/045ce1e40803165c2ba1a2b0c47f6758492c9dc9))

- **sync**: Pin github-config-files workflows to 0.12.0
  ([#569](https://github.com/worganisation/led-matrix-controller/pull/569),
  [`279f57f`](https://github.com/worganisation/led-matrix-controller/commit/279f57fc32f5f6865b265d5c778984ea2f8d165f))

- **sync**: Pin github-config-files workflows to 0.12.1
  ([#570](https://github.com/worganisation/led-matrix-controller/pull/570),
  [`f595882`](https://github.com/worganisation/led-matrix-controller/commit/f595882d5419327289533105cc2840c2fce83ecd))

- **sync**: Pin github-config-files workflows to 0.12.2
  ([#571](https://github.com/worganisation/led-matrix-controller/pull/571),
  [`014bd75`](https://github.com/worganisation/led-matrix-controller/commit/014bd756d4e89cafed8b7525de218beb30723168))

- **sync**: Pin github-config-files workflows to 0.13.0
  ([#572](https://github.com/worganisation/led-matrix-controller/pull/572),
  [`4b98c31`](https://github.com/worganisation/led-matrix-controller/commit/4b98c3129494868a1471cdf9ba02fb23ce31da6d))

- **sync**: Pin github-config-files workflows to 0.13.1
  ([#573](https://github.com/worganisation/led-matrix-controller/pull/573),
  [`54e0a89`](https://github.com/worganisation/led-matrix-controller/commit/54e0a891fd2d259fa39becfa74b1dadd70929a24))

- **sync**: Pin github-config-files workflows to 0.13.2
  ([#574](https://github.com/worganisation/led-matrix-controller/pull/574),
  [`6bdea15`](https://github.com/worganisation/led-matrix-controller/commit/6bdea1552340f06d465b3f93a786771cbc31cd31))

- **sync**: Pin github-config-files workflows to 0.14.0
  ([#575](https://github.com/worganisation/led-matrix-controller/pull/575),
  [`8fe1369`](https://github.com/worganisation/led-matrix-controller/commit/8fe13698c590338f7f7b02da07045c70c64d62e6))

- **sync**: Pin github-config-files workflows to 0.14.2
  ([#582](https://github.com/worganisation/led-matrix-controller/pull/582),
  [`065a07f`](https://github.com/worganisation/led-matrix-controller/commit/065a07f1e837ca732315526d37d7de4f72a00ac8))

### Code Style

- Fixes from prek hooks ([#582](https://github.com/worganisation/led-matrix-controller/pull/582),
  [`065a07f`](https://github.com/worganisation/led-matrix-controller/commit/065a07f1e837ca732315526d37d7de4f72a00ac8))

- Fixes from prek hooks ([#575](https://github.com/worganisation/led-matrix-controller/pull/575),
  [`8fe1369`](https://github.com/worganisation/led-matrix-controller/commit/8fe13698c590338f7f7b02da07045c70c64d62e6))

- Fixes from prek hooks ([#574](https://github.com/worganisation/led-matrix-controller/pull/574),
  [`6bdea15`](https://github.com/worganisation/led-matrix-controller/commit/6bdea1552340f06d465b3f93a786771cbc31cd31))

- Fixes from prek hooks ([#573](https://github.com/worganisation/led-matrix-controller/pull/573),
  [`54e0a89`](https://github.com/worganisation/led-matrix-controller/commit/54e0a891fd2d259fa39becfa74b1dadd70929a24))

- Fixes from prek hooks ([#572](https://github.com/worganisation/led-matrix-controller/pull/572),
  [`4b98c31`](https://github.com/worganisation/led-matrix-controller/commit/4b98c3129494868a1471cdf9ba02fb23ce31da6d))

- Fixes from prek hooks ([#571](https://github.com/worganisation/led-matrix-controller/pull/571),
  [`014bd75`](https://github.com/worganisation/led-matrix-controller/commit/014bd756d4e89cafed8b7525de218beb30723168))

- Fixes from prek hooks ([#570](https://github.com/worganisation/led-matrix-controller/pull/570),
  [`f595882`](https://github.com/worganisation/led-matrix-controller/commit/f595882d5419327289533105cc2840c2fce83ecd))

- Fixes from prek hooks ([#569](https://github.com/worganisation/led-matrix-controller/pull/569),
  [`279f57f`](https://github.com/worganisation/led-matrix-controller/commit/279f57fc32f5f6865b265d5c778984ea2f8d165f))

- Fixes from prek hooks ([#559](https://github.com/worganisation/led-matrix-controller/pull/559),
  [`e7aa5c5`](https://github.com/worganisation/led-matrix-controller/commit/e7aa5c588165582dc42ac2cf649e19e448b55d48))

- Fixes from prek hooks ([#565](https://github.com/worganisation/led-matrix-controller/pull/565),
  [`166ef9d`](https://github.com/worganisation/led-matrix-controller/commit/166ef9d32953c1119cd998c77b87d82b840eb761))

- Fixes from prek hooks ([#564](https://github.com/worganisation/led-matrix-controller/pull/564),
  [`045ce1e`](https://github.com/worganisation/led-matrix-controller/commit/045ce1e40803165c2ba1a2b0c47f6758492c9dc9))

### Features

- Resize now playing artwork
  ([#367](https://github.com/worganisation/led-matrix-controller/pull/367),
  [`52fb271`](https://github.com/worganisation/led-matrix-controller/commit/52fb271e5fa0815b3e2f36430176131a22154b3f))

- Trace sampled matrix renders and idle clears
  ([#568](https://github.com/worganisation/led-matrix-controller/pull/568),
  [`ad61c70`](https://github.com/worganisation/led-matrix-controller/commit/ad61c70426118b54bf59b57d1b5faca1168374b2))

- **display**: Send sampled production frames to Tempo
  ([#578](https://github.com/worganisation/led-matrix-controller/pull/578),
  [`7b324ec`](https://github.com/worganisation/led-matrix-controller/commit/7b324ecc0b62510aec62a9f42d86e7d58f706cd3))

### Testing

- Include artwork size in MQTT discovery coverage
  ([#367](https://github.com/worganisation/led-matrix-controller/pull/367),
  [`52fb271`](https://github.com/worganisation/led-matrix-controller/commit/52fb271e5fa0815b3e2f36430176131a22154b3f))


## v1.13.1 (2026-10-21)

### Bug Fixes

- Publish current MQTT discovery settings state
  ([#558](https://github.com/worganisation/led-matrix-controller/pull/558),
  [`979e759`](https://github.com/worganisation/led-matrix-controller/commit/979e759481baadf8ee0c075ff23c645f50aaf59c))


## v1.13.0 (2026-10-21)

### Bug Fixes

- Allow CodSpeed simulation process personality in container
  ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

- Authenticate benchmark uploads with GitHub OIDC
  ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

- Bound rain scheduling and simulation worker shutdown
  ([#549](https://github.com/worganisation/led-matrix-controller/pull/549),
  [`22df74c`](https://github.com/worganisation/led-matrix-controller/commit/22df74c28083098a7b6c93566c13b6adbb82d6c0))

- Bound rain simulation scheduling and worker lifecycle
  ([#549](https://github.com/worganisation/led-matrix-controller/pull/549),
  [`22df74c`](https://github.com/worganisation/led-matrix-controller/commit/22df74c28083098a7b6c93566c13b6adbb82d6c0))

- Bound setting transitions and validate runtime configuration
  ([#550](https://github.com/worganisation/led-matrix-controller/pull/550),
  [`58585ec`](https://github.com/worganisation/led-matrix-controller/commit/58585ecf0ff70e39e91b791f0dd4f541a1da6a7d))

- Isolate container benchmark caches from runner checkout
  ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

- Keep container test caches outside runner checkout
  ([#554](https://github.com/worganisation/led-matrix-controller/pull/554),
  [`4f1edbe`](https://github.com/worganisation/led-matrix-controller/commit/4f1edbebb65cf1225c29856d69326122add65078))

- Keep content playback interruptible and load artwork asynchronously
  ([#552](https://github.com/worganisation/led-matrix-controller/pull/552),
  [`d7e1600`](https://github.com/worganisation/led-matrix-controller/commit/d7e1600741559439482343b94b755918ad53372b))

- Keep playback interruptible and load artwork in the background
  ([#552](https://github.com/worganisation/led-matrix-controller/pull/552),
  [`d7e1600`](https://github.com/worganisation/led-matrix-controller/commit/d7e1600741559439482343b94b755918ad53372b))

- Let current-value requests cancel setting transitions
  ([#550](https://github.com/worganisation/led-matrix-controller/pull/550),
  [`58585ec`](https://github.com/worganisation/led-matrix-controller/commit/58585ecf0ff70e39e91b791f0dd4f541a1da6a7d))

- Make display scheduling deterministic and recover failed rendering
  ([#554](https://github.com/worganisation/led-matrix-controller/pull/554),
  [`4f1edbe`](https://github.com/worganisation/led-matrix-controller/commit/4f1edbebb65cf1225c29856d69326122add65078))

- Preserve cancellation across combined display interruptions
  ([#554](https://github.com/worganisation/led-matrix-controller/pull/554),
  [`4f1edbe`](https://github.com/worganisation/led-matrix-controller/commit/4f1edbebb65cf1225c29856d69326122add65078))

- Preserve rain when forming a combined display
  ([#548](https://github.com/worganisation/led-matrix-controller/pull/548),
  [`60731d4`](https://github.com/worganisation/led-matrix-controller/commit/60731d49c6e753f4829ff5cc3e02a501de3ee595))

- Preserve running content when forming combinations
  ([#548](https://github.com/worganisation/led-matrix-controller/pull/548),
  [`60731d4`](https://github.com/worganisation/led-matrix-controller/commit/60731d49c6e753f4829ff5cc3e02a501de3ee595))

- Repair benchmark tooling and metadata generation
  ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

- Retain runtime artwork annotation imports
  ([#550](https://github.com/worganisation/led-matrix-controller/pull/550),
  [`58585ec`](https://github.com/worganisation/led-matrix-controller/commit/58585ecf0ff70e39e91b791f0dd4f541a1da6a7d))

- Serialize matrix scheduling and preserve queue ordering
  ([#554](https://github.com/worganisation/led-matrix-controller/pull/554),
  [`4f1edbe`](https://github.com/worganisation/led-matrix-controller/commit/4f1edbebb65cf1225c29856d69326122add65078))

- Synchronize audio frames and serialize capture lifecycle
  ([#553](https://github.com/worganisation/led-matrix-controller/pull/553),
  [`b0b8370`](https://github.com/worganisation/led-matrix-controller/commit/b0b8370e5a0a73d875f54d4c93ddd7b902bcce8f))

- Trust container checkout for benchmark upload
  ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

- Type GIF playback using the format-specific image class
  ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

- Validate configuration and make settings transitions reliable
  ([#550](https://github.com/worganisation/led-matrix-controller/pull/550),
  [`58585ec`](https://github.com/worganisation/led-matrix-controller/commit/58585ecf0ff70e39e91b791f0dd4f541a1da6a7d))

- **audio**: Consume plain-text matrix state via MQTT
  ([#553](https://github.com/worganisation/led-matrix-controller/pull/553),
  [`b0b8370`](https://github.com/worganisation/led-matrix-controller/commit/b0b8370e5a0a73d875f54d4c93ddd7b902bcce8f))

- **audio**: Synchronize frames and serialize stream lifecycle
  ([#553](https://github.com/worganisation/led-matrix-controller/pull/553),
  [`b0b8370`](https://github.com/worganisation/led-matrix-controller/commit/b0b8370e5a0a73d875f54d4c93ddd7b902bcce8f))

### Build System

- Align locked scientific typing dependencies
  ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

- Include validated application settings dependencies
  ([#550](https://github.com/worganisation/led-matrix-controller/pull/550),
  [`58585ec`](https://github.com/worganisation/led-matrix-controller/commit/58585ecf0ff70e39e91b791f0dd4f541a1da6a7d))

- Replace artwork HTTP dependencies with aiohttp
  ([#552](https://github.com/worganisation/led-matrix-controller/pull/552),
  [`d7e1600`](https://github.com/worganisation/led-matrix-controller/commit/d7e1600741559439482343b94b755918ad53372b))

### Chores

- Repair benchmarks and simplify developer tooling
  ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

### Code Style

- Fixes from prek hooks ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

- Fixes from prek hooks ([#553](https://github.com/worganisation/led-matrix-controller/pull/553),
  [`b0b8370`](https://github.com/worganisation/led-matrix-controller/commit/b0b8370e5a0a73d875f54d4c93ddd7b902bcce8f))

- Fixes from prek hooks ([#552](https://github.com/worganisation/led-matrix-controller/pull/552),
  [`d7e1600`](https://github.com/worganisation/led-matrix-controller/commit/d7e1600741559439482343b94b755918ad53372b))

- Fixes from prek hooks ([#554](https://github.com/worganisation/led-matrix-controller/pull/554),
  [`4f1edbe`](https://github.com/worganisation/led-matrix-controller/commit/4f1edbebb65cf1225c29856d69326122add65078))

- Format rain benchmark fixture
  ([#549](https://github.com/worganisation/led-matrix-controller/pull/549),
  [`22df74c`](https://github.com/worganisation/led-matrix-controller/commit/22df74c28083098a7b6c93566c13b6adbb82d6c0))

### Features

- Discover content settings in Home Assistant via MQTT
  ([#556](https://github.com/worganisation/led-matrix-controller/pull/556),
  [`5493934`](https://github.com/worganisation/led-matrix-controller/commit/54939349d88cd81f0d6e83796eaeb15b0fbc7ae4))

- Publish throttled render progress telemetry
  ([#554](https://github.com/worganisation/led-matrix-controller/pull/554),
  [`4f1edbe`](https://github.com/worganisation/led-matrix-controller/commit/4f1edbebb65cf1225c29856d69326122add65078))

### Refactoring

- Remove unused text rendering constants
  ([#551](https://github.com/worganisation/led-matrix-controller/pull/551),
  [`96d4cdc`](https://github.com/worganisation/led-matrix-controller/commit/96d4cdcfa7d5ecd7f524875bdcd4e1e4283d642e))

### Testing

- Narrow selected combination before inspecting content
  ([#548](https://github.com/worganisation/led-matrix-controller/pull/548),
  [`60731d4`](https://github.com/worganisation/led-matrix-controller/commit/60731d49c6e753f4829ff5cc3e02a501de3ee595))

- Patch audio dependencies without implicit module exports
  ([#553](https://github.com/worganisation/led-matrix-controller/pull/553),
  [`b0b8370`](https://github.com/worganisation/led-matrix-controller/commit/b0b8370e5a0a73d875f54d4c93ddd7b902bcce8f))


## v1.12.0 (2026-10-20)

### Bug Fixes

- Let doorbell alerts interrupt combined displays
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

- Preserve native submodule build artifacts during deployment
  ([#546](https://github.com/worganisation/led-matrix-controller/pull/546),
  [`6d0bfcd`](https://github.com/worganisation/led-matrix-controller/commit/6d0bfcdca33a655360ff78f08aeb432cf41c50ba))

- Preserve priority when selecting queued combinations
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

- **ci**: Allow unit test workflow to report PR coverage
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

- **ci**: Avoid cache writes after container ownership cleanup
  ([#536](https://github.com/worganisation/led-matrix-controller/pull/536),
  [`bba855d`](https://github.com/worganisation/led-matrix-controller/commit/bba855d2f056cd207d531e93eb49233e3276b34e))

- **ci**: Build audio dependencies in the test container
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

- **ci**: Preserve runner ownership and scope coverage Git trust
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

- **ci**: Restore checkout ownership and correct coverage arguments
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

- **ci**: Run benchmarks only in their dedicated workflow
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

- **ci**: Support source builds and install coverage reporter
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

- **test**: Stop rain simulation workers after benchmarks
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

### Chores

- Standardise semantic-release defaults
  ([#544](https://github.com/worganisation/led-matrix-controller/pull/544),
  [`8a155bc`](https://github.com/worganisation/led-matrix-controller/commit/8a155bc77efb5f32a71a95e559416b89a6e5b83f))

- **ci**: Sync shared repository workflows
  ([#536](https://github.com/worganisation/led-matrix-controller/pull/536),
  [`bba855d`](https://github.com/worganisation/led-matrix-controller/commit/bba855d2f056cd207d531e93eb49233e3276b34e))

- **deps**: Configure Renovate updates
  ([#537](https://github.com/worganisation/led-matrix-controller/pull/537),
  [`88cda4a`](https://github.com/worganisation/led-matrix-controller/commit/88cda4a78ee97ac7bbf06a14680b49afed92f8ef))

- **deps**: Update dependency mypy to >=2.4.0,<2.5.0
  ([#543](https://github.com/worganisation/led-matrix-controller/pull/543),
  [`a10fd37`](https://github.com/worganisation/led-matrix-controller/commit/a10fd37815d88c3455b219b859a643f58a92d73f))

- **sync**: Pin github-config-files workflows to 0.7.1
  ([#533](https://github.com/worganisation/led-matrix-controller/pull/533),
  [`08ebe52`](https://github.com/worganisation/led-matrix-controller/commit/08ebe52ad580d4fa99fb34eaef8f6ff73fe10cf5))

- **sync**: Pin github-config-files workflows to 0.8.2
  ([#534](https://github.com/worganisation/led-matrix-controller/pull/534),
  [`3ce4e7c`](https://github.com/worganisation/led-matrix-controller/commit/3ce4e7c8d2b6cecb687c4fcea33ea4c9ca9b673c))

### Code Style

- Fixes from prek hooks ([#536](https://github.com/worganisation/led-matrix-controller/pull/536),
  [`bba855d`](https://github.com/worganisation/led-matrix-controller/commit/bba855d2f056cd207d531e93eb49233e3276b34e))

- Fixes from prek hooks ([#534](https://github.com/worganisation/led-matrix-controller/pull/534),
  [`3ce4e7c`](https://github.com/worganisation/led-matrix-controller/commit/3ce4e7c8d2b6cecb687c4fcea33ea4c9ca9b673c))

- Fixes from prek hooks ([#533](https://github.com/worganisation/led-matrix-controller/pull/533),
  [`08ebe52`](https://github.com/worganisation/led-matrix-controller/commit/08ebe52ad580d4fa99fb34eaef8f6ff73fe10cf5))

### Documentation

- Explain combination identity check
  ([#545](https://github.com/worganisation/led-matrix-controller/pull/545),
  [`fd75bd8`](https://github.com/worganisation/led-matrix-controller/commit/fd75bd8682130db1ba0d98ee94fb6a8466772fa8))

### Features

- Deploy stable matrix releases over shared LAN SSH
  ([#546](https://github.com/worganisation/led-matrix-controller/pull/546),
  [`6d0bfcd`](https://github.com/worganisation/led-matrix-controller/commit/6d0bfcdca33a655360ff78f08aeb432cf41c50ba))

- **ci**: Release manually and deploy published releases
  ([#538](https://github.com/worganisation/led-matrix-controller/pull/538),
  [`912d08f`](https://github.com/worganisation/led-matrix-controller/commit/912d08f23eaa4e1286e91058969f5c4747a2d9d7))

- **ci**: Require manually invoked semantic releases
  ([#538](https://github.com/worganisation/led-matrix-controller/pull/538),
  [`912d08f`](https://github.com/worganisation/led-matrix-controller/commit/912d08f23eaa4e1286e91058969f5c4747a2d9d7))

### Refactoring

- **ci**: Use the unified semantic release runner
  ([#538](https://github.com/worganisation/led-matrix-controller/pull/538),
  [`912d08f`](https://github.com/worganisation/led-matrix-controller/commit/912d08f23eaa4e1286e91058969f5c4747a2d9d7))


## v1.11.2 (2026-08-23)

### Bug Fixes

- Configure semantic release SSH remote
  ([#531](https://github.com/worganisation/led-matrix-controller/pull/531),
  [`47e7f73`](https://github.com/worganisation/led-matrix-controller/commit/47e7f73c8bc30365fa6d47826976fa4b026ce817))

- Configure semantic release SSH remote
  ([#530](https://github.com/worganisation/led-matrix-controller/pull/530),
  [`bf1502b`](https://github.com/worganisation/led-matrix-controller/commit/bf1502bafa8d727c65447ce4fce36532ff232e07))

- Remove erroneous initial release changelog
  ([#531](https://github.com/worganisation/led-matrix-controller/pull/531),
  [`47e7f73`](https://github.com/worganisation/led-matrix-controller/commit/47e7f73c8bc30365fa6d47826976fa4b026ce817))

- Restore MQTT subscriptions after reconnect
  ([#526](https://github.com/worganisation/led-matrix-controller/pull/526),
  [`e0d3a72`](https://github.com/worganisation/led-matrix-controller/commit/e0d3a72239732105229dd1d3c49e3a83dca5eb8b))

- Restore MQTT subscriptions after reconnect
  ([#524](https://github.com/worganisation/led-matrix-controller/pull/524),
  [`d32b046`](https://github.com/worganisation/led-matrix-controller/commit/d32b046c2aba4cab2d87bc316dad4988ec5c204f))

- Use deploy key for semantic release pushes
  ([#529](https://github.com/worganisation/led-matrix-controller/pull/529),
  [`182a0c5`](https://github.com/worganisation/led-matrix-controller/commit/182a0c504a0986930f27ac9d141a680ed31e863d))

- **actions**: Remove unsupported reusable input
  ([#523](https://github.com/worganisation/led-matrix-controller/pull/523),
  [`41c2984`](https://github.com/worganisation/led-matrix-controller/commit/41c2984e36fcb1fd521456d1a7f8e989d79c9ffb))

- **actions**: Repair auto-create-pr workflows
  ([#523](https://github.com/worganisation/led-matrix-controller/pull/523),
  [`41c2984`](https://github.com/worganisation/led-matrix-controller/commit/41c2984e36fcb1fd521456d1a7f8e989d79c9ffb))

- **actions**: Update reusable workflow owner
  ([#523](https://github.com/worganisation/led-matrix-controller/pull/523),
  [`41c2984`](https://github.com/worganisation/led-matrix-controller/commit/41c2984e36fcb1fd521456d1a7f8e989d79c9ffb))

- **ci**: Remove superseded snake case workflows
  ([#518](https://github.com/worganisation/led-matrix-controller/pull/518),
  [`7dd3e87`](https://github.com/worganisation/led-matrix-controller/commit/7dd3e870d3ac0cb3ccb73af03811596daa2a884a))

- **ci**: Skip uv setup for Poetry project
  ([#518](https://github.com/worganisation/led-matrix-controller/pull/518),
  [`7dd3e87`](https://github.com/worganisation/led-matrix-controller/commit/7dd3e870d3ac0cb3ccb73af03811596daa2a884a))

- **ci**: Use migrated reusable workflows
  ([#518](https://github.com/worganisation/led-matrix-controller/pull/518),
  [`7dd3e87`](https://github.com/worganisation/led-matrix-controller/commit/7dd3e870d3ac0cb3ccb73af03811596daa2a884a))

### Chores

- Address uv migration review feedback
  ([#527](https://github.com/worganisation/led-matrix-controller/pull/527),
  [`f7bf37e`](https://github.com/worganisation/led-matrix-controller/commit/f7bf37e2e5e07d0b8696af2d23f0b6f8651dca08))

- Migrate dependency management to uv
  ([#527](https://github.com/worganisation/led-matrix-controller/pull/527),
  [`f7bf37e`](https://github.com/worganisation/led-matrix-controller/commit/f7bf37e2e5e07d0b8696af2d23f0b6f8651dca08))

- **sync**: Pin github-config-files workflows to 0.6.0
  ([#518](https://github.com/worganisation/led-matrix-controller/pull/518),
  [`7dd3e87`](https://github.com/worganisation/led-matrix-controller/commit/7dd3e870d3ac0cb3ccb73af03811596daa2a884a))

### Code Style

- Simplify docstring phrasing
  ([`d203e26`](https://github.com/worganisation/led-matrix-controller/commit/d203e26f81b4fdc2411c9dbbfaee8e5b265744c7))

### Continuous Integration

- Let semantic release own deployment
  ([#526](https://github.com/worganisation/led-matrix-controller/pull/526),
  [`e0d3a72`](https://github.com/worganisation/led-matrix-controller/commit/e0d3a72239732105229dd1d3c49e3a83dca5eb8b))

- Remove legacy validation workflow
  ([#526](https://github.com/worganisation/led-matrix-controller/pull/526),
  [`e0d3a72`](https://github.com/worganisation/led-matrix-controller/commit/e0d3a72239732105229dd1d3c49e3a83dca5eb8b))


## v1.11.1 (2026-07-20)

### Bug Fixes

- Handle tick condition safely with try-finally
  ([#497](https://github.com/worganisation/led-matrix-controller/pull/497),
  [`731ffcd`](https://github.com/worganisation/led-matrix-controller/commit/731ffcd57e793547b6ed0a7b9e35f4a78adc7d47))

- Safeguard tick condition with try-finally
  ([#498](https://github.com/worganisation/led-matrix-controller/pull/498),
  [`740a33f`](https://github.com/worganisation/led-matrix-controller/commit/740a33fdc61cf19a44a9e77aa0d165e21646032d))


## v1.11.0 (2025-12-30)


## v1.10.0 (2025-11-20)


## v1.9.0 (2025-05-10)


## v1.8.1 (2025-05-10)


## v1.8.0 (2024-12-01)


## v1.7.2 (2024-11-23)


## v1.7.1 (2024-10-20)


## v1.7.0 (2024-09-15)


## v1.6.1 (2024-09-03)


## v1.6.0 (2024-08-29)


## v1.5.0 (2024-08-18)

### Features

- Add clock content ([#283](https://github.com/worganisation/led-matrix-controller/pull/283),
  [`ff99288`](https://github.com/worganisation/led-matrix-controller/commit/ff992888ad6cd81c0aea14e6b7219c52f0ae18c8))


## v1.4.1 (2024-08-08)


## v1.4.0 (2024-07-21)


## v1.3.0 (2024-07-06)


## v1.2.2 (2024-07-01)


## v1.2.1 (2024-05-18)


## v1.2.0 (2024-05-12)


## v1.1.0 (2024-05-11)


## v1.0.0 (2024-04-27)


## v0.2.1 (2024-03-10)


## v0.2.0 (2024-03-06)


## v0.1.5 (2024-03-03)


## v0.1.4 (2024-03-03)


## v0.1.3 (2024-03-03)


## v0.1.2 (2024-03-03)


## v0.1.1 (2024-03-03)


## v0.1.0 (2023-10-22)

- Initial Release
