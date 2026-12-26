import numpy as np
import pytest

from gesture_control.gestures import Gesture, classify

from hands import make_hand


@pytest.mark.parametrize(
    "hand, expected",
    [
        (dict(index=True, middle=True, ring=True, pinky=True, thumb=(-1, 0)), Gesture.PALM),
        (dict(index=True, middle=True, ring=True, pinky=True), Gesture.PALM),
        (dict(), Gesture.FIST),
        (dict(index=True), Gesture.POINT),
        (dict(index=True, turn=90), Gesture.POINT_RIGHT),
        (dict(index=True, turn=-90), Gesture.POINT_LEFT),
        (dict(index=True, turn=45), Gesture.POINT),
        (dict(index=True, middle=True), Gesture.VICTORY),
        (dict(index=True, middle=True, ring=True), Gesture.THREE),
        (dict(index=True, pinky=True), Gesture.ROCK),
        (dict(thumb=(0, -1)), Gesture.THUMB_UP),
        (dict(thumb=(-0.6, -0.8)), Gesture.THUMB_UP),  # a natural lean
        (dict(thumb=(0, 1)), Gesture.THUMB_DOWN),
        (dict(thumb=(-1, 0)), Gesture.NONE),
        (dict(middle=True), Gesture.NONE),
    ],
)
def test_classify(hand, expected):
    assert classify(make_hand(**hand)) is expected


@pytest.mark.parametrize("turn", [-60, -20, 20, 60, 180])
def test_finger_shapes_survive_rotation(turn):
    assert classify(make_hand(index=True, middle=True, turn=turn)) is Gesture.VICTORY


def test_distance_from_camera_does_not_matter():
    assert classify(make_hand(index=True, pinky=True) * 3) is Gesture.ROCK


def test_wrong_shape_is_rejected():
    with pytest.raises(ValueError):
        classify(np.zeros((20, 3)))
