"""Send YouTube's own keyboard shortcuts to whichever window has focus."""

from __future__ import annotations

from .controller import Action


class Player:
    def __init__(self, dry_run: bool = False):
        self._keyboard = None
        if dry_run:
            return
        # Imported here because pynput needs a display as soon as it loads.
        from pynput.keyboard import Controller, Key

        self._keyboard = Controller()
        self._keys = {
            Action.PLAY_PAUSE: ("k",),
            Action.BACK: ("j",),
            Action.FORWARD: ("l",),
            Action.MUTE: ("m",),
            Action.NEXT_VIDEO: (Key.shift, "n"),
            # System volume: YouTube's arrow keys scroll the page unless the player has focus.
            Action.VOLUME_UP: (Key.media_volume_up,),
            Action.VOLUME_DOWN: (Key.media_volume_down,),
        }

    def __call__(self, action: Action) -> None:
        if self._keyboard is None:
            print(f"[dry run] {action.value}")
            return
        *modifiers, key = self._keys[action]
        with self._keyboard.pressed(*modifiers):
            self._keyboard.tap(key)
