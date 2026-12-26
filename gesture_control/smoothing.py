"""One Euro filter: steady when the hand is still, quick when it moves.

Casiez, Roussel and Vogel, CHI 2012.
"""

from __future__ import annotations

import math


class OneEuro:
    def __init__(self, min_cutoff: float = 1.4, beta: float = 4.0, d_cutoff: float = 1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.reset()

    def reset(self) -> None:
        self._value: float | None = None
        self._speed = 0.0
        self._time = 0.0

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        return 1 / (1 + 1 / (2 * math.pi * cutoff * dt))

    def __call__(self, value: float, now: float) -> float:
        if self._value is None:
            self._value, self._time = value, now
            return value
        dt = max(now - self._time, 1e-3)
        self._time = now
        speed_alpha = self._alpha(self.d_cutoff, dt)
        self._speed += speed_alpha * ((value - self._value) / dt - self._speed)
        self._value += self._alpha(self.min_cutoff + self.beta * abs(self._speed), dt) * (
            value - self._value
        )
        return self._value


class PointFilter:
    def __init__(self):
        self._x, self._y = OneEuro(), OneEuro()

    def reset(self) -> None:
        self._x.reset()
        self._y.reset()

    def __call__(self, point: tuple[float, float], now: float) -> tuple[float, float]:
        return self._x(point[0], now), self._y(point[1], now)
