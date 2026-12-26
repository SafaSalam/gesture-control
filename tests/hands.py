"""Build simple 21-point hands for tests. x points right and y points down."""

import numpy as np


def make_hand(index=False, middle=False, ring=False, pinky=False, thumb=None, turn=0.0):
    """An upright hand; `thumb` is None (tucked) or a direction; `turn` is in degrees."""
    points = np.zeros((21, 3))
    points[0] = (0, 0, 0)
    for slot, (straight, x) in enumerate(
        zip((index, middle, ring, pinky), (-0.03, -0.01, 0.01, 0.03))
    ):
        base = 5 + 4 * slot
        points[base] = (x, -0.09, 0)
        points[base + 1] = (x, -0.13, 0)
        if straight:
            points[base + 2], points[base + 3] = (x, -0.15, 0), (x, -0.17, 0)
        else:
            points[base + 2], points[base + 3] = (x, -0.11, -0.03), (x, -0.08, -0.02)
    points[1], points[2] = (-0.02, -0.02, 0), (-0.04, -0.04, 0)
    if thumb is None:
        points[3], points[4] = (-0.04, -0.07, -0.02), (-0.01, -0.08, -0.03)
    else:
        step = np.array((*thumb, 0), dtype=float) * 0.06
        points[3], points[4] = points[2] + step, points[2] + 2 * step
    angle = np.radians(turn)
    rotation = np.array(
        [[np.cos(angle), -np.sin(angle), 0], [np.sin(angle), np.cos(angle), 0], [0, 0, 1]]
    )
    return points @ rotation.T
