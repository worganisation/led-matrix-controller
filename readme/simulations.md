# Cellular simulations

[← LED Matrix Controller](../README.md#simulations) · [Scene source](https://github.com/worganisation/led-matrix-controller/tree/b9882d7e6b04abc96f5d9e50a83dcc762ba48cf3/led_matrix_controller/content/automata)

These seven previews use the [cellular simulations branch](https://github.com/worganisation/led-matrix-controller/pull/593). In a checkout that includes the scenes, run `make preview SCENE=ant-colony` and open [the emulator](http://localhost:8888). Use the ID under each image to try another scene. The preview runs with MQTT disconnected.

## Give the ants a choice

| Ant Colony | Foraging Ants |
| :---: | :---: |
| ![Scouts on two fixed paths from a pink nest](simulations/ant-colony.gif) | ![Free-roaming workers follow fading scent trails](simulations/foraging-ants.gif) |
| `ant-colony` | `foraging-ants` |
| White scouts leave the nest on two fixed circuits. Gold carriers reinforce the busy route until its food runs out. | There are no fixed paths here. A worker follows its nose and leaves a scent on the way home. Watch a short route get busier. |

## Watch a network grow

| Bioluminescent Coral | Mycelium · 2× |
| :---: | :---: |
| ![Blue branches carry white flashes and fade to violet](simulations/bioluminescent-coral.gif) | ![A green network reveals a gold path through a maze](simulations/mycelium.gif) |
| `bioluminescent-coral` | `mycelium` |
| A new cell needs exactly one living neighbour. White flashes run through the branches before violet patches clear space for new growth. | Growth explores a maze in green. Nutrients trace the shortest routes back in gold and unused branches fade. |

## Follow a single pixel

| Reversible Gas · 2× | Pixel Replicator | Cyclic Territories |
| :---: | :---: | :---: |
| ![A W scatters into particles and reassembles](simulations/reversible-gas.gif) | ![A pixel ant splits into four copies](simulations/pixel-replicator.gif) | ![Three colours chase one another in spirals](simulations/cyclic-territories.gif) |
| `reversible-gas` | `pixel-replicator` | `cyclic-territories` |
| A W scatters. The simulation reverses its steps in 2×2 blocks to put every pixel back. | An odd number of lit neighbours switches a cell on. Four copies drift apart and meet across the edges. | Turquoise eats purple, purple eats amber and amber eats turquoise. Three hungry neighbours turn a cell. |
