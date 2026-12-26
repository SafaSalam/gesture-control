"""Decide what each gesture does. No camera, GUI or network in here."""

from __future__ import annotations

from enum import Enum
from typing import Callable

from .canvas import Canvas, Point
from .gestures import POINTING, Gesture
from .hold import Hold, HoldDetector
from .smoothing import PointFilter


class Mode(Enum):
    CONTROL = "Control"
    DRAW = "Draw"


class Action(Enum):
    PLAY_PAUSE = "Play / pause"
    BACK = "Back 10 s"
    FORWARD = "Forward 10 s"
    VOLUME_UP = "Volume up"
    VOLUME_DOWN = "Volume down"
    MUTE = "Mute / unmute"
    NEXT_VIDEO = "Next video"
    SWITCH_MODE = "Switch mode"
    NEXT_COLOUR = "Next colour"
    UNDO = "Undo"
    CLEAR = "Clear drawing"
    ASK_AI = "Ask AI"
    DISMISS = "Close answer"


HOLDS = {
    Mode.CONTROL: {
        Gesture.PALM: Hold(0.6),
        Gesture.POINT_LEFT: Hold(0.5, repeat=0.8),
        Gesture.POINT_RIGHT: Hold(0.5, repeat=0.8),
        Gesture.THUMB_UP: Hold(0.5, repeat=0.25),
        Gesture.THUMB_DOWN: Hold(0.5, repeat=0.25),
        Gesture.FIST: Hold(1.0),  # a resting hand looks like a fist
        Gesture.THREE: Hold(0.9),
        Gesture.VICTORY: Hold(0.7),
        Gesture.ROCK: Hold(1.0),
    },
    Mode.DRAW: {
        Gesture.PALM: Hold(0.6),
        Gesture.THREE: Hold(0.5, repeat=0.8),
        Gesture.THUMB_UP: Hold(0.6, repeat=0.8),
        Gesture.THUMB_DOWN: Hold(1.0),
        Gesture.VICTORY: Hold(0.7),
        Gesture.ROCK: Hold(1.0),
    },
}

ACTIONS = {
    Mode.CONTROL: {
        Gesture.PALM: Action.PLAY_PAUSE,
        Gesture.POINT_LEFT: Action.BACK,
        Gesture.POINT_RIGHT: Action.FORWARD,
        Gesture.THUMB_UP: Action.VOLUME_UP,
        Gesture.THUMB_DOWN: Action.VOLUME_DOWN,
        Gesture.FIST: Action.MUTE,
        Gesture.THREE: Action.NEXT_VIDEO,
        Gesture.VICTORY: Action.SWITCH_MODE,
        Gesture.ROCK: Action.ASK_AI,
    },
    Mode.DRAW: {
        Gesture.THREE: Action.NEXT_COLOUR,
        Gesture.THUMB_UP: Action.UNDO,
        Gesture.THUMB_DOWN: Action.CLEAR,
        Gesture.VICTORY: Action.SWITCH_MODE,
        Gesture.ROCK: Action.ASK_AI,
    },
}

PLAYER_ACTIONS = frozenset(
    {
        Action.PLAY_PAUSE,
        Action.BACK,
        Action.FORWARD,
        Action.VOLUME_UP,
        Action.VOLUME_DOWN,
        Action.MUTE,
        Action.NEXT_VIDEO,
    }
)

EDGE = 0.18  # the middle of the camera view covers the whole screen
PEN_DOWN = 0.10  # seconds of pointing before ink starts
PEN_UP = 0.15  # ink survives a misread this long
ERASE_AFTER = 0.25


def to_screen(point: Point) -> Point:
    def stretch(value: float) -> float:
        return min(1.0, max(0.0, (value - EDGE) / (1 - 2 * EDGE)))

    return stretch(point[0]), stretch(point[1])


class Controller:
    """Feed it one reading per camera frame.

    `play` receives player actions; `ask` is called to screenshot and ask the AI.
    """

    def __init__(
        self,
        canvas: Canvas,
        play: Callable[[Action], None],
        ask: Callable[[], None],
    ):
        self.canvas = canvas
        self.mode = Mode.CONTROL
        self.answer_open = False
        self.cursor: Point | None = None
        self.erasing = False
        self._play, self._ask = play, ask
        self._holds = HoldDetector()
        self._filter = PointFilter()
        self._point_since: float | None = None
        self._point_seen = 0.0
        self._fist_since: float | None = None

    @property
    def gesture(self) -> Gesture:
        return self._holds.current

    def progress(self, now: float) -> float:
        if self.pending_action is None:
            return 0.0
        return self._holds.progress(now, HOLDS[self.mode])

    @property
    def pending_action(self) -> Action | None:
        return self._action_for(self._holds.current)

    def _action_for(self, gesture: Gesture) -> Action | None:
        if gesture is Gesture.PALM and self.answer_open:
            return Action.DISMISS
        return ACTIONS[self.mode].get(gesture)

    def update(self, gesture: Gesture, fingertip: Point | None, now: float) -> Action | None:
        """Handle one frame. `fingertip` is the index tip in 0..1 camera coordinates."""
        if fingertip is None:
            gesture, self.cursor = Gesture.NONE, None
            self._filter.reset()
        else:
            self.cursor = to_screen(self._filter(fingertip, now))

        if self.mode is Mode.DRAW:
            self._draw(gesture, now)

        fired = self._holds.update(gesture, now, HOLDS[self.mode])
        action = self._action_for(fired) if fired else None
        if action:
            self._perform(action)
        return action

    def stop(self) -> None:
        """Forget the hand, for example when tracking is paused."""
        self._holds.reset()
        self._filter.reset()
        self.cursor = None
        self._end_drawing()

    def _end_drawing(self) -> None:
        self.canvas.lift()
        self._point_since = self._fist_since = None
        self.erasing = False

    def _draw(self, gesture: Gesture, now: float) -> None:
        if gesture in POINTING:
            if self._point_since is None:
                self._point_since = now
            self._point_seen = now
            if now - self._point_since >= PEN_DOWN:
                self.canvas.draw_to(self.cursor)
        elif self._point_since is not None and (
            self.cursor is None or now - self._point_seen >= PEN_UP
        ):
            self._point_since = None
            self.canvas.lift()

        if gesture is Gesture.FIST:
            if self._fist_since is None:
                self._fist_since = now
            self.erasing = now - self._fist_since >= ERASE_AFTER
            if self.erasing:
                self.canvas.erase_at(self.cursor)
        else:
            self._fist_since, self.erasing = None, False

    def _perform(self, action: Action) -> None:
        if action in PLAYER_ACTIONS:
            self._play(action)
        elif action is Action.SWITCH_MODE:
            self._end_drawing()
            self.mode = Mode.DRAW if self.mode is Mode.CONTROL else Mode.CONTROL
        elif action is Action.NEXT_COLOUR:
            self.canvas.next_colour()
        elif action is Action.UNDO:
            self.canvas.undo()
        elif action is Action.CLEAR:
            self.canvas.clear()
        elif action is Action.ASK_AI:
            self._ask()
        elif action is Action.DISMISS:
            self.answer_open = False
