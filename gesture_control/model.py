"""Fetch MediaPipe's hand model once and keep it in the user's cache."""

from __future__ import annotations

import hashlib
import os
import ssl
import tempfile
import urllib.request
from pathlib import Path

URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
CACHE = Path.home() / ".cache" / "gesture-control"


def _valid(data: bytes) -> bool:
    return hashlib.sha256(data).hexdigest() == SHA256


def _download() -> bytes:
    import certifi

    context = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or certifi.where())
    with urllib.request.urlopen(URL, timeout=60, context=context) as response:
        return response.read()


def load_model(cache: Path = CACHE, download=_download) -> bytes:
    path = cache / "hand_landmarker.task"
    if path.exists():
        data = path.read_bytes()
        if _valid(data):
            return data
    print("Downloading the hand tracking model (8 MB, first run only)...")
    data = download()
    if not _valid(data):
        raise RuntimeError("The downloaded hand model is damaged. Please try again.")
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as file:
        file.write(data)
    os.replace(file.name, path)
    return data
