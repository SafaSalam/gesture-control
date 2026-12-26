import hashlib

import pytest

from gesture_control import model


@pytest.fixture
def good(monkeypatch):
    monkeypatch.setattr(model, "SHA256", hashlib.sha256(b"good").hexdigest())


def test_downloads_once(good, tmp_path):
    calls = []

    def download():
        calls.append(1)
        return b"good"

    assert model.load_model(tmp_path, download) == b"good"
    assert model.load_model(tmp_path, download) == b"good"
    assert len(calls) == 1


def test_damaged_cache_is_replaced(good, tmp_path):
    (tmp_path / "hand_landmarker.task").write_bytes(b"half")
    assert model.load_model(tmp_path, lambda: b"good") == b"good"


def test_damaged_download_is_refused(good, tmp_path):
    with pytest.raises(RuntimeError, match="damaged"):
        model.load_model(tmp_path, lambda: b"bad")
    assert list(tmp_path.iterdir()) == []
