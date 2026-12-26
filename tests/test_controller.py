import pytest

from gesture_control.canvas import COLOURS, Canvas
from gesture_control.controller import ACTIONS, HOLDS, Action, Controller, Mode, to_screen
from gesture_control.gestures import Gesture


class Rig:
    def __init__(self):
        self.played, self.asked, self.now = [], 0, 0.0
        self.canvas = Canvas()
        self.controller = Controller(self.canvas, self.played.append, self._ask)

    def _ask(self):
        self.asked += 1

    def show(self, gesture, seconds, start=(0.5, 0.5), end=None):
        end = end or start
        frames = round(seconds * 30)
        for i in range(frames):
            t = i / max(1, frames - 1)
            tip = tuple(a + (b - a) * t for a, b in zip(start, end))
            self.controller.update(gesture, tip, self.now)
            self.now += 1 / 30

    def hide(self, seconds=0.4):
        for _ in range(round(seconds * 30)):
            self.controller.update(Gesture.NONE, None, self.now)
            self.now += 1 / 30

    def draw_mode(self):
        self.show(Gesture.VICTORY, 1)
        self.hide()
        assert self.controller.mode is Mode.DRAW


@pytest.fixture
def rig():
    return Rig()


@pytest.mark.parametrize(
    "gesture, action",
    [
        (Gesture.PALM, Action.PLAY_PAUSE),
        (Gesture.POINT_LEFT, Action.BACK),
        (Gesture.POINT_RIGHT, Action.FORWARD),
        (Gesture.THUMB_UP, Action.VOLUME_UP),
        (Gesture.THUMB_DOWN, Action.VOLUME_DOWN),
        (Gesture.FIST, Action.MUTE),
        (Gesture.THREE, Action.NEXT_VIDEO),
    ],
)
def test_player_gestures(rig, gesture, action):
    rig.show(gesture, 1.1)
    assert set(rig.played) == {action}


def test_every_action_has_a_hold_time():
    for mode, actions in ACTIONS.items():
        assert set(actions) <= set(HOLDS[mode])


def test_victory_toggles_mode_once_per_hold(rig):
    rig.show(Gesture.VICTORY, 3)
    assert rig.controller.mode is Mode.DRAW
    rig.hide()
    rig.show(Gesture.VICTORY, 1)
    assert rig.controller.mode is Mode.CONTROL


def test_pointing_draws_and_never_touches_the_video(rig):
    rig.draw_mode()
    rig.show(Gesture.POINT_LEFT, 1, (0.3, 0.5), (0.7, 0.5))
    rig.hide()
    rig.show(Gesture.FIST, 1.5, (0.1, 0.1))
    rig.show(Gesture.PALM, 1.5)
    assert rig.played == []
    assert len(rig.canvas.strokes) == 1


def test_a_misread_frame_does_not_break_the_line(rig):
    rig.draw_mode()
    rig.show(Gesture.POINT, 0.5, (0.3, 0.5), (0.4, 0.5))
    rig.show(Gesture.VICTORY, 0.07, (0.4, 0.5))
    rig.show(Gesture.POINT, 0.5, (0.4, 0.5), (0.6, 0.5))
    assert len(rig.canvas.strokes) == 1


def test_losing_the_hand_ends_the_line(rig):
    rig.draw_mode()
    rig.show(Gesture.POINT, 0.5, (0.3, 0.3))
    rig.controller.update(Gesture.NONE, None, rig.now)
    rig.show(Gesture.POINT, 0.5, (0.7, 0.7))
    assert len(rig.canvas.strokes) == 2


def test_fist_erases(rig):
    rig.draw_mode()
    rig.show(Gesture.POINT, 0.5, (0.5, 0.5))
    rig.show(Gesture.FIST, 1, (0.5, 0.5))
    assert rig.canvas.strokes == []


def test_colour_undo_and_clear(rig):
    rig.draw_mode()
    rig.show(Gesture.THREE, 0.6)
    assert rig.canvas.colour == COLOURS[1]
    for x in (0.3, 0.5, 0.7):
        rig.hide()
        rig.show(Gesture.POINT, 0.4, (x, 0.5))
    rig.hide()
    rig.show(Gesture.THUMB_UP, 0.8)
    assert len(rig.canvas.strokes) == 2
    rig.hide()
    rig.show(Gesture.THUMB_DOWN, 1.2)
    assert rig.canvas.strokes == []


@pytest.mark.parametrize("draw", [False, True])
def test_rock_sign_asks_once(rig, draw):
    if draw:
        rig.draw_mode()
    rig.show(Gesture.ROCK, 4)
    assert rig.asked == 1


def test_palm_closes_the_answer_before_it_controls_the_video(rig):
    rig.controller.answer_open = True
    rig.show(Gesture.PALM, 3)
    assert not rig.controller.answer_open
    assert rig.played == []
    rig.hide()
    rig.show(Gesture.PALM, 1)
    assert rig.played == [Action.PLAY_PAUSE]


def test_middle_of_the_camera_reaches_the_screen_edges():
    assert to_screen((0.5, 0.5)) == pytest.approx((0.5, 0.5))
    assert to_screen((0.1, 0.95)) == (0, 1)
