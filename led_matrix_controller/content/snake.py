"""Autonomous Snake cellular automaton."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import StrEnum
from functools import lru_cache
from itertools import islice
from threading import Lock
from typing import TYPE_CHECKING, Annotated, ClassVar, Literal

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from utils import MqttClient, const
from utils.helpers import to_kebab_case

from .automaton import Automaton, Mask, MaskGen, TargetSlice
from .base import GridView, StateBase
from .clock import Symbol
from .dynamic_content import DynamicContent
from .setting import FrequencySetting, ParameterSetting

if TYPE_CHECKING:
    from collections.abc import Generator

    from numpy.typing import DTypeLike

Cell = tuple[int, int]
DIRECTIONS = ((0, 1), (1, 0), (0, -1), (-1, 0))
MAX_INTELLIGENCE = 100
ROUTE_INTELLIGENCE = MAX_INTELLIGENCE - 1
MIN_WIDTH = 2
CELL_SIZE = 4
COLUMNS = (const.MATRIX_WIDTH - 4) // CELL_SIZE
ROWS = (const.MATRIX_HEIGHT - 12) // CELL_SIZE
START = ROWS // 2, COLUMNS // 2
INITIAL_LENGTH = 3
MAX_FOOD = 3
RESTART_TICKS = const.seconds_to_ticks(2)
TOPIC = f"/{to_kebab_case(const.HOSTNAME)}/snake"
APPLE = "#ff5446"
GOLD = "#ffc54b"
MINT = "#66ffbd"


def counter_topic(slug: str) -> str:
    """Build the retained MQTT topic shared by a counter and its discovery entry.

    Args:
        slug: Snake counter name in snake case.

    Returns:
        The counter's state topic on this controller.
    """
    return f"{TOPIC}/parameter/{slug.replace('_', '-')}"


def _cycle(rows: int, columns: int) -> dict[Cell, int]:
    """Index an adjacent loop through the board in traversal order.

    Args:
        rows: Playfield height in cells.
        columns: Playfield width in cells.

    Returns:
        A position for each cell except the bottom-left corner on odd-area boards.
    """
    if rows % 2 and not columns % 2:
        return {(x, y): index for (y, x), index in _cycle(columns, rows).items()}

    # Reserve column zero for the return leg. On an odd board extend the
    # bottom horizontal edges in pairs, leaving one corner for the last move.
    height = rows - rows % 2
    path = [(y, 0) for y in range(height)]
    for y in reversed(range(height)):
        if y % 2:
            for x in range(1, columns):
                path.append((y, x))
                if y == rows - 2 and x % 2:
                    path.extend(((y + 1, x), (y + 1, x + 1)))
        else:
            path.extend((y, x) for x in reversed(range(1, columns)))

    return {cell: index for index, cell in enumerate(path)}


class ScoreScope(StrEnum):
    """Record shown beside the crown."""

    SESSION = "session"
    ALL_TIME = "all_time"


class State(StateBase):
    """States of a single playfield cell."""

    EMPTY = 0, " "
    HEAD = 1, "O", (102, 255, 189, 255)
    BODY = 2, "o", (19, 201, 148, 255)
    FOOD = 3, "*", (255, 84, 70, 255)


@dataclass(kw_only=True, slots=True, eq=False)
class Snake(Automaton):
    """Run autonomous rounds on the display clock, including the restart delay."""

    IS_OPAQUE: ClassVar[bool] = True
    STATE: ClassVar[type[StateBase]] = State

    x_pos: int = 0
    y_pos: int = 0
    width_pixels: Annotated[
        int,
        ParameterSetting(
            minimum=MIN_WIDTH,
            validator=lambda size: not isinstance(size, bool),
            maximum=6,
            icon="mdi:relative-scale",
            unit_of_measurement="px",
            display_mode="slider",
        ),
    ] = CELL_SIZE
    intelligence: Annotated[
        int,
        ParameterSetting(
            minimum=0,
            maximum=MAX_INTELLIGENCE,
            icon="mdi:directions",
            unit_of_measurement="%",
            display_mode="slider",
        ),
    ] = ROUTE_INTELLIGENCE
    score_scope: Annotated[
        ScoreScope,
        ParameterSetting(icon="mdi:trophy", invoke_settings_callback=True),
    ] = ScoreScope.SESSION
    snake_speed: Annotated[
        int,
        FrequencySetting(
            minimum=1,
            maximum=1000,
            validator=lambda ticks: not isinstance(ticks, bool),
            icon="mdi:speedometer",
            unit_of_measurement="ticks",
        ),
    ] = 10
    food_generation_freq: Annotated[
        int,
        FrequencySetting(
            minimum=1,
            maximum=10000,
            validator=lambda ticks: not isinstance(ticks, bool),
            icon="mdi:food-apple",
            unit_of_measurement="ticks",
        ),
    ] = 100
    turn_chance: Annotated[
        int,
        ParameterSetting(
            minimum=0,
            maximum=100,
            icon="mdi:dice-multiple",
            unit_of_measurement="%",
        ),
    ] = 5
    turn_cooldown: Annotated[
        int,
        ParameterSetting(
            minimum=0,
            maximum=64,
            icon="mdi:timer-sand",
            unit_of_measurement="ticks",
        ),
    ] = 16

    head_location: Cell = field(default=START, init=False)
    direction: Cell = field(default=DIRECTIONS[0], init=False)
    snake_length: int = field(default=0, init=False)
    food_count: int = field(default=0, init=False)
    session_best: int = field(default=0, init=False)
    all_time_best: int = field(default=0, init=False)
    _record_lock: Lock = field(default_factory=Lock, init=False, repr=False)
    _cell_size: int = field(default=CELL_SIZE, init=False)
    _route: dict[Cell, int] = field(default_factory=dict, init=False, repr=False)
    _shown_best: int = field(default=0, init=False)
    status: Literal["playing", "lost", "won"] = field(default="playing", init=False)

    _last_turn_tick: int = field(default=0, init=False)
    _restart_ticks: int = field(default=0, init=False)
    _tick_due: bool = field(default=False, init=False)
    _image: GridView = field(init=False, repr=False)
    mqtt_client: MqttClient | None = field(default=None, init=False, repr=False)

    def zeros(self, *, dtype: DTypeLike = np.int_) -> GridView:
        """Allocate a logical grid with room for the border and score strip on screen.

        Args:
            dtype: Element type for states, ages or masks.

        Returns:
            An empty array with one entry per playable cell.
        """
        return np.zeros(
            (
                (const.MATRIX_HEIGHT - 12) // self._cell_size,
                (const.MATRIX_WIDTH - 4) // self._cell_size,
            ),
            dtype=dtype,
        )

    @property
    def high_score(self) -> int:
        """Read the selected record.

        Returns:
            Apples collected in the best round for the chosen scope.
        """
        if self.score_scope == ScoreScope.ALL_TIME:
            return self.all_time_best

        return self.session_best

    def setting_update_callback(self, update_setting: str | None = None) -> None:
        """Refresh the reported record even while the game is queued.

        Args:
            update_setting: Setting changed by the controller, if any.
        """
        if update_setting == "score_scope":
            self.publish_counts()
            return

        Automaton.setting_update_callback(self, update_setting)

    def restore_record(self, value: object) -> None:
        """Recover the broker's retained record without lowering a newer score.

        Args:
            value: Decoded record from the controller's dedicated MQTT topic.
        """
        capacity = ((const.MATRIX_HEIGHT - 12) // MIN_WIDTH) * (
            (const.MATRIX_WIDTH - 4) // MIN_WIDTH
        )
        if not isinstance(value, int) or isinstance(value, bool):
            return

        if not 0 < value <= capacity - INITIAL_LENGTH:
            return

        with self._record_lock:
            if value == self.all_time_best:
                return

            # A local score may have reached the broker before its retained reply.
            if self.all_time_best:
                self._store_record(max(value, self.all_time_best))
            else:
                self.all_time_best = value

        self.publish_counts()

    def _record_score(self) -> None:
        """Keep session and retained records independent of the display selection."""
        score = self.snake_length - INITIAL_LENGTH
        self.session_best = max(self.session_best, score)
        with self._record_lock:
            if score <= self.all_time_best:
                return

            self._store_record(score)

    def _store_record(self, score: int) -> None:
        """Synchronise the local and retained maximum while holding the record lock.

        Args:
            score: Highest known score across display sessions.
        """
        self.all_time_best = score
        if self.mqtt_client is not None:
            self.mqtt_client.publish(
                counter_topic("all_time_best"),
                score,
                qos=1,
                retain=True,
            )

    def publish_counts(self) -> None:
        """Report the board counters and selected record to Home Assistant."""
        if self.mqtt_client is None:
            return

        for slug, value in (
            ("snake_length", self.snake_length),
            ("food_count", self.food_count),
            ("high_score", self.high_score),
        ):
            self.mqtt_client.publish(counter_topic(slug), value, qos=1, retain=True)

    def _reset(self) -> None:
        """Start moving towards the first apple on a fresh grid."""
        if self._cell_size != self.width_pixels:
            self._cell_size = self.width_pixels
            self.pixels = self.zeros()
            self.durations = self.zeros()
            for rule in self.rules:
                rule.target_view = self.pixels[rule.target_slice]

        rows, columns = self.shape
        self._route = (
            _cycle(rows, columns) if self.intelligence == MAX_INTELLIGENCE else {}
        )
        if self._route:
            # Every loop begins with a straight run along the outer edge.
            start = list(islice(self._route, INITIAL_LENGTH))
            row, col = start[-1]
            self.direction = row - start[-2][0], col - start[-2][1]
        else:
            row, col = rows // 2, columns // 2
            self.direction = DIRECTIONS[0]

        self.head_location = row, col
        dy, dx = self.direction
        self.snake_length = INITIAL_LENGTH
        self.status = "playing"
        self._last_turn_tick = self._restart_ticks = self.frame_index = 0

        self.pixels.fill(State.EMPTY.state)
        self.durations.fill(0)
        self.pixels[self.head_location] = State.HEAD.state
        for age in range(1, INITIAL_LENGTH):
            cell = row - dy * age, col - dx * age
            self.pixels[cell] = State.BODY.state
            self.durations[cell] = age

        self.pixels[row + dy * 3, col + dx * 3] = State.FOOD.state
        self.food_count = 1
        self.publish_counts()
        self._draw()

    def _spawn_food(self) -> None:
        """Place an apple on a free cell, reserving an odd loop's exit until last."""
        empty = self.pixels == State.EMPTY.state
        if self.snake_length < len(self._route) < self.pixels.size:
            empty[-1, 0] = False

        free = np.flatnonzero(empty)
        if free.size:
            self.pixels.flat[const.RNG.choice(free)] = State.FOOD.state
            self.food_count += 1

    def _next_head(self) -> Cell | None:
        """Choose a safe step using the configured chance of planning a food route.

        Returns:
            A neighbouring cell, or None if the walls and body trap the head.
        """
        if self._route:
            return self._perfect_step()

        rows, columns = self.shape
        row, col = self.head_location
        dy, dx = self.direction
        # The tail vacates its cell on any move into it.
        blocked = (self.pixels == State.BODY.state) & (
            self.durations < self.snake_length - 1
        )
        blocked[row, col] = True
        available = [
            (row + dr, col + dc)
            for dr, dc in (self.direction, (-dx, dy), (dx, -dy))
            if 0 <= row + dr < rows
            and 0 <= col + dc < columns
            and not blocked[row + dr, col + dc]
        ]
        if not available:
            return None

        if (
            self.frame_index - self._last_turn_tick >= self.turn_cooldown
            and self.turn_chance
            and const.RNG.integers(100) < self.turn_chance
        ):
            turns = [cell for cell in available if cell != (row + dy, col + dx)]
            if turns:
                return turns[const.RNG.integers(len(turns))]

        if (
            self.intelligence < ROUTE_INTELLIGENCE
            and const.RNG.integers(100) >= self.intelligence
        ):
            return available[const.RNG.integers(len(available))]

        return self._food_route(available, blocked)

    def _perfect_step(self) -> Cell:
        """Advance in cycle order, taking shortcuts that preserve a path to food.

        Returns:
            The farthest neighbouring step that passes neither tail nor apple.
            The immediate successor is always safe because the tail vacates it.
        """
        row, col = self.head_location
        size = len(self._route)
        if self.snake_length == size:
            corner = self.shape[0] - 1, 0
            if abs(row - corner[0]) + col == 1:
                return corner

        return self._shortcut(row, col, self._route[self.head_location])

    def _shortcut(self, row: int, col: int, start: int) -> Cell:
        """Keep the body in cycle order and never skip an uneaten apple.

        Args:
            row: Head row.
            col: Head column.
            start: Head index on the cycle.

        Returns:
            The next cycle cell or a closer safe neighbour toward food.
        """
        size = len(self._route)
        tail = divmod(int(self.durations.argmax()), self.shape[1])
        limit = max(1, (self._route[tail] - start) % size - 1)
        for y, x in np.argwhere(self.pixels == State.FOOD.state):
            if (y, x) in self._route:
                limit = min(limit, (self._route[y, x] - start) % size)

        best = 0
        destination = self.head_location
        for dy, dx in DIRECTIONS:
            cell = row + dy, col + dx
            if cell in self._route:
                distance = (self._route[cell] - start) % size
                if best < distance <= limit:
                    best = distance
                    destination = cell

        return destination

    def _food_route(self, available: list[Cell], blocked: Mask) -> Cell:
        """Find the first step of a shortest path to an apple.

        Args:
            available: Legal steps in steering order.
            blocked: Obstacles, also used to mark visited cells.

        Returns:
            First step of the selected route or the first safe move.
        """
        rows, columns = self.shape
        queue = deque((cell, cell) for cell in available)
        for cell in available:
            blocked[cell] = True

        while queue:
            position, first = queue.popleft()
            if self.pixels[position] == State.FOOD.state:
                return first

            y, x = position
            for dr, dc in DIRECTIONS:
                ny, nx = y + dr, x + dc
                if 0 <= ny < rows and 0 <= nx < columns and not blocked[ny, nx]:
                    blocked[ny, nx] = True
                    queue.append(((ny, nx), first))

        return available[0]

    def _move(self) -> None:
        """Choose a legal step and evolve head, body and tail simultaneously."""
        if (destination := self._next_head()) is None:
            self.status = "lost"
            return

        row, col = self.head_location
        direction = destination[0] - row, destination[1] - col
        if direction != self.direction:
            self._last_turn_tick = self.frame_index
            self.direction = direction

        self.head_location = destination

        if self.pixels[destination] == State.FOOD.state:
            self.food_count -= 1
            self.snake_length += 1
            self._record_score()
            if self.snake_length == self.pixels.size:
                self.status = "won"

        self._apply_rules(self.pixels, self.frame_index)
        body = self.pixels == State.BODY.state
        self.durations[body] += 1
        self.durations[~body] = 0

    def _tick(self) -> None:
        """Advance only the visible round or its end-of-round hold."""
        if self.status != "playing":
            self._restart_ticks += 1
            if self._restart_ticks >= RESTART_TICKS:
                self._reset()

            return

        self.frame_index += 1
        previous = self.snake_length, self.food_count
        moving = self.frame_index % self.snake_speed == 0
        if moving:
            self._move()

        if self.status == "playing" and (
            not self.food_count
            or (
                self.food_count < MAX_FOOD
                and self.frame_index % self.food_generation_freq == 0
            )
        ):
            self._spawn_food()

        changed = previous != (self.snake_length, self.food_count)
        if changed:
            self.publish_counts()

        if moving or changed:
            self._draw()

    # Run rules on demand so a worker cannot play ahead of the displayed board.
    __iter__ = DynamicContent.__iter__

    def refresh_content(self) -> Generator[None, None, None]:
        """Present the saved frame before advancing the simulation on resumption.

        Yields:
            One matrix frame, including held frames between moves.
        """
        if not self.snake_length:
            self._reset()

        self._tick_due = False
        yield

        while self.active:
            self._tick_due = True
            yield

    def teardown(self) -> None:
        """End the display session when Snake is removed from the queue."""
        self.session_best = 0
        self.snake_length = self.food_count = 0
        self.publish_counts()

    def get_content(self) -> GridView:
        """Advance only when the scheduler presents the requested frame.

        Returns:
            The full RGBA image for this simulation tick.
        """
        if self._route and self.intelligence < MAX_INTELLIGENCE:
            self._route.clear()

        if self._cell_size != self.width_pixels or (
            self.intelligence == MAX_INTELLIGENCE and not self._route
        ):
            self._reset()
            self._tick_due = False

        if self._shown_best != self.high_score:
            self._draw()

        if self._tick_due and self.active:
            self._tick_due = False
            self._tick()

        return self._image

    def _draw(self) -> None:
        """Render the playfield, facing eyes and score strip at native panel size."""
        self._shown_best = self.high_score
        size = self._cell_size
        image = _background(self.snake_length - INITIAL_LENGTH, self._shown_best).copy()
        draw = ImageDraw.Draw(image)

        if self.status != "playing":
            _result(draw, won=self.status == "won")
            self._image = np.asarray(image)
            return

        left = (const.MATRIX_WIDTH - self.shape[1] * size) // 2
        top = (const.MATRIX_HEIGHT + 8 - self.shape[0] * size) // 2
        draw.rounded_rectangle((0, 8, 63, 63), radius=3, outline="#235489")

        for y, x in np.argwhere(self.pixels == State.FOOD.state):
            _apple(draw, left + size * int(x), top + size * int(y), size)

        for y, x in np.argwhere(self.pixels == State.BODY.state):
            col, row = left + size * int(x), top + size * int(y)
            draw.rectangle((col, row, col + size - 1, row + size - 1), fill="#13c994")
            bottom = row + size - 1
            draw.line((col, bottom, col + size - 1, bottom), fill="#00876f")

        y, x = self.head_location
        col, row = left + size * x, top + size * y
        draw.rectangle((col, row, col + size - 1, row + size - 1), fill=MINT)
        dy, dx = self.direction
        radius = (size - 1) / 2
        for side in (-1, 1):
            eye_x = col + round(radius * (1 + dx + dy * side))
            eye_y = row + round(radius * (1 + dy + dx * side))
            draw.point((eye_x, eye_y), "#021b28")

        self._image = np.asarray(image)


def _result(draw: ImageDraw.ImageDraw, *, won: bool) -> None:
    """Draw the result on a clean black playfield beneath the score strip.

    Args:
        draw: Drawing surface for the current frame.
        won: Whether the snake filled the board.
    """
    colour = GOLD if won else APPLE
    draw.rounded_rectangle((0, 8, 63, 63), radius=3, outline=colour)
    draw.fontmode = "1"
    draw.text(
        (32, 36),
        "YOU WIN" if won else "GAME OVER",
        fill=colour,
        font=ImageFont.load_default(size=9),
        anchor="mm",
    )


@Snake.rule(State.EMPTY)
def move_snake_tail(ca: Snake, target_slice: TargetSlice) -> MaskGen:
    """Clear the oldest segment unless the new length still includes it.

    Args:
        ca: Current Snake simulation.
        target_slice: Playfield covered by the rule.

    Returns:
        A mask generator for cells falling behind the tail.
    """

    def expired(_pixels: GridView) -> Mask:
        """Select cells that have reached the tail's age.

        Args:
            _pixels: Grid before this move.

        Returns:
            A mask of expired segments.
        """
        return np.greater_equal(ca.durations[target_slice], ca.snake_length - 1)

    return expired


@Snake.rule(State.BODY)
def follow_head_with_body(_ca: Snake, target_slice: TargetSlice) -> MaskGen:
    """Turn the previous head into the newest body cell.

    Args:
        _ca: Current Snake simulation.
        target_slice: Playfield covered by the rule.

    Returns:
        A mask generator for the old head.
    """
    return lambda pixels: np.equal(pixels[target_slice], State.HEAD.state)


@Snake.rule(State.HEAD)
def move_snake_head(ca: Snake, target_slice: TargetSlice) -> MaskGen:
    """Advance into the chosen cell, including a departing tail.

    Args:
        ca: Current Snake simulation.
        target_slice: Playfield covered by the rule.

    Returns:
        A mask generator for the next head position.
    """

    def head(_pixels: GridView) -> Mask:
        """Mark the destination selected by the steering rules.

        Args:
            _pixels: Grid before this move.

        Returns:
            A mask containing one destination cell.
        """
        mask = ca.fresh_mask()
        mask[ca.head_location] = True
        return mask[target_slice]

    return head


@lru_cache(maxsize=1)
def _background(score: int, high_score: int) -> Image.Image:
    """Reuse the score strip between meals.

    Args:
        score: Apples eaten this round.
        high_score: Best round in the selected scope.

    Returns:
        The background to copy before drawing the moving cells.
    """
    image = Image.new("RGBA", (const.MATRIX_WIDTH, const.MATRIX_HEIGHT), "black")
    draw = ImageDraw.Draw(image)
    _apple(draw, 2, 1)
    _number(draw, 9, score, "#fff5dd")
    draw.polygon(
        [(42, 1), (44, 3), (45, 1), (46, 3), (48, 1), (47, 5), (43, 5)],
        fill=GOLD,
    )
    _number(draw, 51, high_score, GOLD)

    return image


def _apple(draw: ImageDraw.ImageDraw, x: int, y: int, size: int = CELL_SIZE) -> None:
    """Fit a fruit inside a single cell.

    Args:
        draw: Native-resolution panel drawing surface.
        x: Left edge of the cell.
        y: Top edge of the cell.
        size: Side length of the cell in pixels.
    """
    if size != CELL_SIZE:
        draw.rectangle((x, y, x + size - 1, y + size - 1), fill=APPLE)
        draw.point((x + size - 1, y), "#9eed3e")
        return

    draw.rectangle((x, y + 1, x + 3, y + 2), fill=APPLE)
    draw.line((x + 1, y + 3, x + 2, y + 3), fill="#e52846")
    draw.point((x + 1, y + 1), "#ffe998")
    draw.line((x + 2, y, x + 3, y), fill="#9eed3e")


def _number(draw: ImageDraw.ImageDraw, x: int, value: int, colour: str) -> None:
    """Draw a score using the clock's three-by-five digits.

    Args:
        draw: Native-resolution panel drawing surface.
        x: Left edge of the first digit.
        value: Apples collected in one round.
        colour: Digit colour.
    """
    for digit in f"{value:03d}":
        for row, column in np.argwhere(Symbol.get(digit, (1, 1))):
            draw.point((x + int(column), 1 + int(row)), colour)

        x += 4
