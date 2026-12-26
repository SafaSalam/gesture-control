"""Turn 21 MediaPipe hand landmarks into a named gesture.

Pure maths, no camera or GUI. Input is MediaPipe's *world* landmarks (metres,
x to the right, y down), so the result does not depend on distance to the camera
or on the shape of the image.
"""

from __future__ import annotations

from enum import Enum

import numpy as np

WRIST = 0
THUMB_MCP, THUMB_IP, THUMB_TIP = 2, 3, 4
INDEX_TIP = 8
# (knuckle, middle joint, fingertip) for index, middle, ring, pinky
FINGERS = ((5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20))

# Limits sit between the values measured on MediaPipe's sample photos.
STRAIGHT_FINGER = 1.05  # tip over middle joint, from the wrist: curled <= 0.82, straight >= 1.23
STRAIGHT_THUMB_DEG = 145
THUMB_REACH = 0.55  # thumb tip to index knuckle, in palm lengths: tucked <= 0.46, out >= 0.65


class Gesture(Enum):
    NONE = "none"
    PALM = "open palm"
    FIST = "fist"
    POINT_LEFT = "point left"
    POINT_RIGHT = "point right"
    POINT = "point"  # any other direction
    VICTORY = "victory"
    THREE = "three fingers"
    ROCK = "rock sign"
    THUMB_UP = "thumb up"
    THUMB_DOWN = "thumb down"


POINTING = frozenset({Gesture.POINT, Gesture.POINT_LEFT, Gesture.POINT_RIGHT})

_BY_FINGERS = {
    (True, True, True, True): Gesture.PALM,
    (True, True, False, False): Gesture.VICTORY,
    (True, True, True, False): Gesture.THREE,
    (True, False, False, True): Gesture.ROCK,
}


def _angle(a, b, c) -> float:
    """Angle at b, in degrees. 180 means a, b and c are in a straight line."""
    u, v = a - b, c - b
    norm = np.linalg.norm(u) * np.linalg.norm(v)
    if norm == 0:
        return 0.0
    return float(np.degrees(np.arccos(np.clip(np.dot(u, v) / norm, -1, 1))))


def _dominant_direction(vector, margin: float = 1.4) -> str | None:
    """left/right/up/down, or None when the vector is too diagonal to call."""
    x, y = float(vector[0]), float(vector[1])
    if abs(x) > margin * abs(y):
        return "right" if x > 0 else "left"
    if abs(y) > margin * abs(x):
        return "down" if y > 0 else "up"
    return None


def classify(landmarks) -> Gesture:
    points = np.asarray(landmarks, dtype=float)
    if points.shape != (21, 3):
        raise ValueError(f"expected 21 landmarks with x, y, z; got {points.shape}")

    from_wrist = np.linalg.norm(points - points[WRIST], axis=1)
    fingers = tuple(
        bool(from_wrist[tip] > STRAIGHT_FINGER * from_wrist[pip]) for _, pip, tip in FINGERS
    )
    if fingers in _BY_FINGERS:
        return _BY_FINGERS[fingers]

    if fingers == (True, False, False, False):
        direction = _dominant_direction(points[INDEX_TIP] - points[FINGERS[0][0]])
        return {"left": Gesture.POINT_LEFT, "right": Gesture.POINT_RIGHT}.get(
            direction, Gesture.POINT
        )

    if not any(fingers):
        palm = np.linalg.norm(points[FINGERS[1][0]] - points[WRIST])
        reach = np.linalg.norm(points[THUMB_TIP] - points[FINGERS[0][0]])
        thumb_out = (
            reach > THUMB_REACH * palm
            and _angle(points[THUMB_MCP], points[THUMB_IP], points[THUMB_TIP])
            > STRAIGHT_THUMB_DEG
        )
        if not thumb_out:
            return Gesture.FIST
        # Thumbs lean naturally, so be less strict than for pointing.
        direction = _dominant_direction(points[THUMB_TIP] - points[THUMB_MCP], margin=1.1)
        return {"up": Gesture.THUMB_UP, "down": Gesture.THUMB_DOWN}.get(
            direction, Gesture.NONE
        )
    return Gesture.NONE
