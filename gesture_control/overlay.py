"""Transparent, click-through window that sits on top of the video."""

from __future__ import annotations

import time

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QScreen,
)
from PySide6.QtWidgets import QWidget

from .canvas import ERASER_RADIUS, Canvas
from .controller import ACTIONS, Controller, Mode
from .gestures import Gesture

PANEL = QColor(14, 16, 22, 225)
TEXT = QColor("#f4f5f7")
MUTED = QColor("#a9afbd")
MARGIN = 24
PANEL_WIDTH = 248
GUIDE_SECONDS = 12
TOAST_SECONDS = 1.1
SHOT_MAX_SIDE = 1600
SHAPE = Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop


def guide_rows(mode: Mode) -> list[tuple[str, str]]:
    rows = [(gesture.value, action.value) for gesture, action in ACTIONS[mode].items()]
    if mode is Mode.DRAW:
        rows = [("point", "Draw"), ("fist", "Erase"), *rows]
    return [(gesture.capitalize(), action) for gesture, action in rows]


def paint_strokes(painter: QPainter, canvas: Canvas, width: float, height: float) -> None:
    thickness = max(4.0, width / 260)
    for stroke in canvas.strokes:
        points = [QPointF(x * width, y * height) for x, y in stroke.points]
        path = QPainterPath(points[0])
        for a, b in zip(points[1:], points[2:]):
            path.quadTo(a, (a + b) / 2)
        path.lineTo(points[-1] + QPointF(0.01, 0))  # so a single dot still shows
        for colour, extra in ((QColor(0, 0, 0, 110), 3), (QColor(stroke.colour), 0)):
            painter.setPen(
                QPen(
                    colour,
                    thickness + extra,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            painter.drawPath(path)


def screenshot(screen: QScreen, canvas: Canvas) -> bytes | None:
    """JPEG of the screen plus the drawing, or None if the system refused."""
    shot = screen.grabWindow(0)
    if shot.isNull():
        return None
    shot = QPixmap.fromImage(shot.toImage())
    shot.setDevicePixelRatio(1)
    if max(shot.width(), shot.height()) > SHOT_MAX_SIDE:
        shot = shot.scaled(
            SHOT_MAX_SIDE,
            SHOT_MAX_SIDE,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    # Some systems leave transparent windows out of screenshots, so draw the ink again.
    painter = QPainter(shot)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint_strokes(painter, canvas, shot.width(), shot.height())
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    return bytes(buffer.data()) if shot.save(buffer, "JPEG", 85) else None


class Overlay(QWidget):
    def __init__(self, controller: Controller, screen: QScreen, show_preview: bool = True):
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        if QGuiApplication.platformName() == "xcb":
            # X11 window managers put full-screen video above "always on top" windows.
            flags |= Qt.WindowType.BypassWindowManagerHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setGeometry(screen.geometry())
        self.controller = controller
        self.show_preview = show_preview
        self.ink_only = False  # hides the webcam picture and panels during a screenshot
        self.paused = False
        self.thinking = False
        self.answer = ""
        self._preview: QImage | None = None
        self._toast, self._toast_until = "", 0.0
        self.show_guide()

    def show_guide(self) -> None:
        self._guide_until = time.monotonic() + GUIDE_SECONDS

    def show_toast(self, text: str, seconds: float = TOAST_SECONDS) -> None:
        self._toast, self._toast_until = text, time.monotonic() + seconds
        self.update()

    def show_answer(self, text: str) -> None:
        self.answer = text
        self.controller.answer_open = True
        self.update()

    def set_preview(self, image: QImage) -> None:
        self._preview = image

    # Painting

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        paint_strokes(painter, self.controller.canvas, self.width(), self.height())
        if not self.ink_only:
            now = time.monotonic()
            self._paint_cursor(painter, now)
            bottom = self._paint_status(painter, now)
            if now < self._guide_until:
                self._paint_guide(painter, bottom + 12)
            if self.controller.answer_open:
                self._paint_answer(painter)
            elif self.thinking:
                self._paint_toast(painter, "Asking AI...")
            elif now < self._toast_until:
                self._paint_toast(painter, self._toast)
        painter.end()

    def _font(self, pixels: int, bold: bool = False) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(pixels)
        font.setBold(bold)
        return font

    def _panel(self, painter: QPainter, rect: QRectF) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(PANEL)
        painter.drawRoundedRect(rect, 12, 12)
        painter.setBrush(Qt.BrushStyle.NoBrush)

    def _paint_cursor(self, painter: QPainter, now: float) -> None:
        cursor = self.controller.cursor
        if cursor is None or self.paused:
            return
        centre = QPointF(cursor[0] * self.width(), cursor[1] * self.height())
        colour = QColor(self.controller.canvas.colour)
        if self.controller.mode is Mode.DRAW:
            radius = ERASER_RADIUS * self.width() if self.controller.erasing else 9
            painter.setPen(QPen(QColor(0, 0, 0, 150), 5))
            painter.drawEllipse(centre, radius, radius)
            painter.setPen(QPen(TEXT if self.controller.erasing else colour, 2.5))
            painter.drawEllipse(centre, radius, radius)

    def _paint_status(self, painter: QPainter, now: float) -> float:
        """Preview, mode and hold ring. Returns the y where the panel ends."""
        controller = self.controller
        preview = self._preview if self.show_preview and not self.paused else None
        inner = PANEL_WIDTH - 24
        picture = inner * preview.height() / preview.width() + 12 if preview else 0
        left = self.width() - PANEL_WIDTH - MARGIN
        rect = QRectF(left, MARGIN, PANEL_WIDTH, picture + 68)
        self._panel(painter, rect)
        if preview:
            target = QRectF(left + 12, MARGIN + 12, inner, picture - 12)
            clip = QPainterPath()
            clip.addRoundedRect(target, 6, 6)
            painter.save()
            painter.setClipPath(clip)
            painter.drawImage(target, preview)
            painter.restore()

        top = MARGIN + picture
        action = controller.pending_action
        if self.paused:
            title, detail = "Paused", "Resume from the tray icon"
        else:
            title = f"{controller.mode.value} mode"
            if action:
                detail = action.value
            elif controller.cursor is None:
                detail = "Show one hand"
            else:
                detail = "Hand found"
        painter.setPen(TEXT)
        painter.setFont(self._font(16, bold=True))
        painter.drawText(QRectF(left + 14, top + 12, 170, 22), Qt.AlignmentFlag.AlignVCenter, title)
        painter.setPen(MUTED)
        painter.setFont(self._font(14))
        painter.drawText(QRectF(left + 14, top + 34, 178, 22), Qt.AlignmentFlag.AlignVCenter, detail)

        ring = QRectF(left + PANEL_WIDTH - 48, top + 17, 34, 34)
        ink = QColor(controller.canvas.colour)
        painter.setPen(QPen(QColor(255, 255, 255, 50), 4))
        painter.drawEllipse(ring)
        progress = 0.0 if self.paused else controller.progress(now)
        if progress:
            painter.setPen(QPen(ink, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring, 90 * 16, -round(progress * 360 * 16))
        if controller.mode is Mode.DRAW:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ink)
            painter.drawEllipse(ring.center(), 8, 8)
            painter.setBrush(Qt.BrushStyle.NoBrush)
        return rect.bottom()

    def _paint_guide(self, painter: QPainter, top: float) -> None:
        rows = guide_rows(self.controller.mode)
        left = self.width() - PANEL_WIDTH - MARGIN
        self._panel(painter, QRectF(left, top, PANEL_WIDTH, 24 * len(rows) + 20))
        painter.setFont(self._font(13))
        for index, (gesture, action) in enumerate(rows):
            line = QRectF(left + 14, top + 10 + 24 * index, PANEL_WIDTH - 28, 24)
            painter.setPen(MUTED)
            painter.drawText(line, Qt.AlignmentFlag.AlignVCenter, gesture)
            painter.setPen(TEXT)
            painter.drawText(
                line, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, action
            )

    def _paint_toast(self, painter: QPainter, text: str) -> None:
        painter.setFont(self._font(20, bold=True))
        width = painter.fontMetrics().horizontalAdvance(text) + 48
        rect = QRectF((self.width() - width) / 2, self.height() * 0.78, width, 52)
        self._panel(painter, rect)
        painter.setPen(TEXT)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def _paint_answer(self, painter: QPainter) -> None:
        width = min(620.0, self.width() - PANEL_WIDTH - 4 * MARGIN)
        limit = self.height() - 2 * MARGIN - 70
        for size in (18, 16, 14, 12):  # shrink rather than cut off a long answer
            painter.setFont(self._font(size))
            text = painter.boundingRect(QRectF(0, 0, width - 40, 10000), SHAPE, self.answer)
            if text.height() <= limit:
                break
        height = min(text.height(), limit)
        rect = QRectF(MARGIN, self.height() - MARGIN - height - 62, width, height + 62)
        self._panel(painter, rect)
        painter.setPen(TEXT)
        painter.drawText(QRectF(rect.x() + 20, rect.y() + 18, width - 40, height), SHAPE, self.answer)
        painter.setPen(MUTED)
        painter.setFont(self._font(13))
        painter.drawText(
            QRectF(rect.x() + 20, rect.bottom() - 34, width - 40, 20),
            Qt.AlignmentFlag.AlignVCenter,
            "Hold an open palm to close",
        )
