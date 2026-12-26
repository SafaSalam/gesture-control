"""Command line entry point: wires camera, gestures, overlay, YouTube and AI together."""

from __future__ import annotations

import argparse
import signal
import sys
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .ai import AIError, Assistant
from .canvas import Canvas
from .controller import Action, Controller
from .overlay import Overlay, screenshot
from .player import Player

HIDE_PANELS_MS = 200  # time for the screen to redraw without the webcam picture


class Session(QObject):
    """Everything that happens after a camera reading arrives."""

    _answered = Signal(str)

    def __init__(self, player, assistant: Assistant, screen, show_preview: bool = True):
        super().__init__()
        size = screen.geometry()
        self.canvas = Canvas(size.width() / size.height())
        self.controller = Controller(self.canvas, player, self.ask_ai)
        self.overlay = Overlay(self.controller, screen, show_preview)
        self.assistant = assistant
        self.screen = screen
        self._answered.connect(self._show_answer)

    def on_reading(self, reading) -> None:
        if self.overlay.paused:
            return
        self.overlay.set_preview(reading.preview)
        action = self.controller.update(reading.gesture, reading.fingertip, reading.time)
        if action is Action.SWITCH_MODE:
            self.overlay.show_guide()
            self.overlay.show_toast(f"{self.controller.mode.value} mode")
        elif action and action not in (Action.ASK_AI, Action.DISMISS):
            self.overlay.show_toast(action.value)
        self.overlay.update()

    def set_paused(self, paused: bool) -> None:
        self.controller.stop()
        self.overlay.paused = paused
        self.overlay.update()

    def clear(self) -> None:
        self.canvas.clear()
        self.overlay.update()

    def ask_ai(self) -> None:
        if self.overlay.thinking:
            return
        if not self.assistant.ready:
            self.overlay.show_answer("No OpenAI key. Set OPENAI_API_KEY and start the app again.")
            return
        self.controller.answer_open = False
        self.overlay.thinking = True
        self.overlay.ink_only = True
        self.overlay.repaint()
        QTimer.singleShot(HIDE_PANELS_MS, self._capture)

    def _capture(self) -> None:
        jpeg = screenshot(self.screen, self.canvas)
        self.overlay.ink_only = False
        self.overlay.update()
        if jpeg is None:
            self._show_answer("Could not take a screenshot. Allow screen recording for your terminal.")
            return
        threading.Thread(target=self._ask, args=(jpeg,), daemon=True).start()

    def _ask(self, jpeg: bytes) -> None:
        try:
            answer = self.assistant.ask(jpeg)
        except AIError as error:
            answer = str(error)
        except Exception as error:  # never leave "Asking AI..." on screen for good
            answer = f"Something went wrong: {error}"
        self._answered.emit(answer)

    def _show_answer(self, text: str) -> None:
        self.overlay.thinking = False
        self.overlay.show_answer(text)


def make_tray(app: QApplication, session: Session) -> QSystemTrayIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#ff3b5c"))
    painter.drawEllipse(6, 6, 52, 52)
    painter.end()

    menu = QMenu()
    pause = QAction("Pause gestures", menu, checkable=True)
    pause.toggled.connect(session.set_paused)
    clear = QAction("Clear drawing", menu)
    clear.triggered.connect(session.clear)
    leave = QAction("Quit", menu)
    leave.triggered.connect(app.quit)
    menu.addActions([pause, clear, leave])

    tray = QSystemTrayIcon(QIcon(pixmap), app)
    tray.setToolTip("Gesture Control")
    tray.setContextMenu(menu)
    tray.menu = menu  # Qt does not keep the menu alive for us
    tray.show()
    return tray


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="gesture-control",
        description="Control YouTube, draw over videos and ask AI with hand gestures.",
    )
    parser.add_argument("--camera", type=int, default=0, help="camera number (default 0)")
    parser.add_argument("--screen", type=int, default=0, help="screen number (default 0)")
    parser.add_argument("--model", help="OpenAI model to ask (or set GESTURE_AI_MODEL)")
    parser.add_argument("--prompt", help="what to ask about each screenshot")
    parser.add_argument("--no-preview", action="store_true", help="hide the webcam picture")
    parser.add_argument(
        "--dry-run", action="store_true", help="print player actions instead of pressing keys"
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Gesture Control")
    app.setQuitOnLastWindowClosed(False)

    screens = app.screens()
    if not 0 <= args.screen < len(screens):
        print(f"There is no screen {args.screen}. Found {len(screens)}.", file=sys.stderr)
        return 2

    # Imported late so that --help stays fast.
    from .model import load_model
    from .tracker import Tracker, open_camera

    try:
        model = load_model()
        camera = open_camera(args.camera)
    except (OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1

    session = Session(
        Player(args.dry_run),
        Assistant(args.model, args.prompt),
        screens[args.screen],
        show_preview=not args.no_preview,
    )
    tracker = Tracker(camera, model)

    def on_reading(reading) -> None:
        try:
            session.on_reading(reading)
        finally:
            tracker.consumed()

    def on_failure(message: str) -> None:
        print(message, file=sys.stderr)
        app.exit(1)

    tracker.reading.connect(on_reading, Qt.ConnectionType.QueuedConnection)
    tracker.failed.connect(on_failure, Qt.ConnectionType.QueuedConnection)

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    wake = QTimer()  # lets Python notice Ctrl+C while Qt is running
    wake.timeout.connect(lambda: None)
    wake.start(200)

    tray = make_tray(app, session)
    session.overlay.show()
    tracker.start()
    print("Running. Quit from the tray icon or press Ctrl+C here.")
    try:
        return app.exec()
    finally:
        tracker.stop()
        tray.hide()
