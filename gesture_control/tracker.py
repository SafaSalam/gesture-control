"""Webcam and MediaPipe, on a background thread."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from .gestures import INDEX_TIP, Gesture, classify

PREVIEW_WIDTH = 224
BONES = [(c.start, c.end) for c in vision.HandLandmarksConnections.HAND_CONNECTIONS]
MAX_FAILED_READS = 60


@dataclass(frozen=True)
class Reading:
    gesture: Gesture
    fingertip: tuple[float, float] | None
    preview: QImage
    time: float


def open_camera(index: int) -> cv2.VideoCapture:
    """Call on the main thread: macOS can only ask for camera permission there."""
    camera = cv2.VideoCapture(index)
    if not camera.isOpened():
        camera.release()
        raise RuntimeError(
            f"Could not open camera {index}. Close other apps using it, allow camera access "
            "for your terminal, or choose another with --camera 1."
        )
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return camera


class HandReader:
    """Reads one hand from BGR frames, seen as in a mirror."""

    def __init__(self, model: bytes):
        self._landmarker = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_buffer=model),
                running_mode=vision.RunningMode.VIDEO,
                num_hands=1,
                min_hand_detection_confidence=0.6,
                min_tracking_confidence=0.6,
            )
        )
        self._last_ms = -1

    def read(self, frame: np.ndarray, now: float) -> Reading:
        rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
        # MediaPipe insists on strictly increasing timestamps.
        self._last_ms = max(self._last_ms + 1, int(now * 1000))
        result = self._landmarker.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), self._last_ms
        )
        gesture, fingertip = Gesture.NONE, None
        height = round(PREVIEW_WIDTH * rgb.shape[0] / rgb.shape[1])
        preview = cv2.resize(rgb, (PREVIEW_WIDTH, height), interpolation=cv2.INTER_AREA)
        if result.hand_landmarks:
            hand = result.hand_landmarks[0]
            gesture = classify([(p.x, p.y, p.z) for p in result.hand_world_landmarks[0]])
            fingertip = (hand[INDEX_TIP].x, hand[INDEX_TIP].y)
            dots = [(round(p.x * PREVIEW_WIDTH), round(p.y * height)) for p in hand]
            for start, end in BONES:
                cv2.line(preview, dots[start], dots[end], (255, 255, 255), 1, cv2.LINE_AA)
        image = QImage(
            preview.data, PREVIEW_WIDTH, height, PREVIEW_WIDTH * 3, QImage.Format.Format_RGB888
        ).copy()
        return Reading(gesture, fingertip, image, now)

    def close(self) -> None:
        self._landmarker.close()


class Tracker(QThread):
    reading = Signal(object)
    failed = Signal(str)

    def __init__(self, camera: cv2.VideoCapture, model: bytes):
        super().__init__()
        self._camera, self._model = camera, model
        self._stop = threading.Event()
        self._consumed = threading.Event()
        self._consumed.set()

    def consumed(self) -> None:
        """The GUI is ready for the next reading, so slow painting never builds a backlog."""
        self._consumed.set()

    def stop(self) -> None:
        self._stop.set()
        self.wait(5000)

    def run(self) -> None:
        reader = None
        try:
            reader = HandReader(self._model)
            failures = 0
            while not self._stop.is_set():
                ok, frame = self._camera.read()
                if not ok:
                    failures += 1
                    if failures >= MAX_FAILED_READS:
                        raise RuntimeError("The camera stopped sending pictures.")
                    time.sleep(0.03)
                    continue
                failures = 0
                reading = reader.read(frame, time.monotonic())
                if self._consumed.is_set():
                    self._consumed.clear()
                    self.reading.emit(reading)
        except Exception as error:
            self.failed.emit(str(error))
        finally:
            if reader:
                reader.close()
            self._camera.release()
