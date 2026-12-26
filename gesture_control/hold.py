"""Make gestures deliberate: a gesture acts only after being held for a while."""

from __future__ import annotations

from dataclasses import dataclass

from .gestures import Gesture


@dataclass(frozen=True)
class Hold:
    seconds: float
    repeat: float | None = None  # fire again this often while still held


class HoldDetector:
    """Fires once per hold. Brief misreadings shorter than `grace` are ignored."""

    def __init__(self, grace: float = 0.15):
        self.grace = grace
        self.reset()

    def reset(self) -> None:
        self.current = Gesture.NONE
        self._since = 0.0
        self._fired_at: float | None = None
        self._pending: Gesture | None = None
        self._pending_since = 0.0

    def update(self, gesture: Gesture, now: float, holds: dict[Gesture, Hold]) -> Gesture | None:
        if gesture is self.current:
            self._pending = None
        elif gesture is not self._pending:
            self._pending, self._pending_since = gesture, now
        if self._pending is not None and now - self._pending_since >= self.grace:
            self.current, self._since = self._pending, self._pending_since
            self._pending, self._fired_at = None, None

        hold = holds.get(self.current)
        # While another gesture is pending we no longer see this one, so never fire it.
        if hold is None or self._pending is not None:
            return None
        if self._fired_at is None:
            due = now - self._since >= hold.seconds
        else:
            due = hold.repeat is not None and now - self._fired_at >= hold.repeat
        if not due:
            return None
        self._fired_at = now
        return self.current

    def progress(self, now: float, holds: dict[Gesture, Hold]) -> float:
        """0..1 towards the first firing, for the on-screen ring."""
        hold = holds.get(self.current)
        if hold is None or self._fired_at is not None:
            return 0.0
        return min(1.0, max(0.0, (now - self._since) / hold.seconds))
