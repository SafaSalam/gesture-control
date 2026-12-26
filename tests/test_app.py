import time

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from gesture_control import app as app_module
from gesture_control.ai import AIError
from gesture_control.gestures import Gesture
from gesture_control.overlay import screenshot


class FakeAssistant:
    ready = True

    def __init__(self, result="It is a graph."):
        self.result, self.pictures = result, []

    def ask(self, jpeg):
        self.pictures.append(jpeg)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.fixture(scope="module")
def qt():
    return QApplication.instance() or QApplication([])


def make_session(qt, assistant):
    session = app_module.Session(lambda action: None, assistant, qt.primaryScreen())
    session.overlay.show()
    qt.processEvents()
    return session


def wait_for(qt, condition, seconds=5):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "timed out"
        qt.processEvents()
        time.sleep(0.01)


@pytest.mark.parametrize("result", ["It is a graph.", AIError("No quota"), ValueError("boom")])
def test_asking_always_ends_with_something_on_screen(qt, result):
    session = make_session(qt, FakeAssistant(result))
    session.ask_ai()
    assert session.overlay.ink_only  # webcam picture is hidden for the screenshot
    wait_for(qt, lambda: session.controller.answer_open)
    assert not session.overlay.ink_only and not session.overlay.thinking
    expected = result if isinstance(result, str) else str(result)
    assert expected in session.overlay.answer
    assert session.assistant.pictures[0].startswith(b"\xff\xd8")


def test_no_key_means_no_screenshot(qt):
    assistant = FakeAssistant()
    assistant.ready = False
    session = make_session(qt, assistant)
    session.ask_ai()
    assert "OPENAI_API_KEY" in session.overlay.answer
    assert not session.overlay.thinking and assistant.pictures == []


def test_screenshot_contains_the_drawing(qt):
    session = make_session(qt, FakeAssistant())
    session.canvas.draw_to((0.2, 0.5))
    session.canvas.draw_to((0.8, 0.5))
    image = QImage.fromData(screenshot(session.screen, session.canvas))
    pixel = image.pixelColor(image.width() // 2, image.height() // 2)
    ink = QColor(session.canvas.colour)
    assert abs(pixel.red() - ink.red()) < 30 and abs(pixel.green() - ink.green()) < 40


def test_pausing_ignores_the_hand(qt):
    from types import SimpleNamespace

    session = make_session(qt, FakeAssistant())
    session.set_paused(True)
    session.on_reading(
        SimpleNamespace(gesture=Gesture.PALM, fingertip=(0.5, 0.5), preview=None, time=1.0)
    )
    assert session.controller.cursor is None
