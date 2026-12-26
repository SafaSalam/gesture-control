"""Strokes drawn over the video. Points are 0..1 fractions of the screen."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

Point = tuple[float, float]

COLOURS = ("#ff3b5c", "#ffd23f", "#3ddc97", "#4cc9f0", "#ffffff")
ERASER_RADIUS = 0.05  # fraction of screen width


@dataclass
class Stroke:
    colour: str
    points: list[Point] = field(default_factory=list)


class Canvas:
    def __init__(self, aspect: float = 16 / 9):
        self.aspect = aspect  # screen width / height
        self.strokes: list[Stroke] = []
        self.colour_index = 0
        self._drawing = False

    @property
    def colour(self) -> str:
        return COLOURS[self.colour_index]

    def next_colour(self) -> None:
        self.colour_index = (self.colour_index + 1) % len(COLOURS)

    def draw_to(self, point: Point) -> None:
        if not self._drawing:
            self.strokes.append(Stroke(self.colour))
            self._drawing = True
        self.strokes[-1].points.append(point)

    def lift(self) -> None:
        self._drawing = False

    def undo(self) -> None:
        self.lift()
        if self.strokes:
            self.strokes.pop()

    def clear(self) -> None:
        self.lift()
        self.strokes.clear()

    def erase_at(self, centre: Point, radius: float = ERASER_RADIUS) -> None:
        """Rub out what is under the eraser, splitting strokes it passes through."""
        self.lift()
        kept: list[Stroke] = []
        for stroke in self.strokes:
            points = self._densify(stroke.points, radius / 4)
            run: list[Point] = []
            pieces: list[Stroke] = []
            for point in points:
                if self._distance(point, centre) > radius:
                    run.append(point)
                elif run:
                    pieces.append(Stroke(stroke.colour, run))
                    run = []
            if run:
                pieces.append(Stroke(stroke.colour, run))
            untouched = len(pieces) == 1 and len(pieces[0].points) == len(points)
            kept.extend([stroke] if untouched else pieces)
        self.strokes = kept

    def _distance(self, a: Point, b: Point) -> float:
        return math.hypot(a[0] - b[0], (a[1] - b[1]) / self.aspect)

    def _densify(self, points: list[Point], step: float) -> list[Point]:
        """Fill long gaps, so a fast stroke cannot slip under the eraser."""
        if not points:
            return []
        result = [points[0]]
        for a, b in zip(points, points[1:]):
            count = max(1, math.ceil(self._distance(a, b) / step))
            result.extend(
                (a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count)
                for i in range(1, count + 1)
            )
        return result
