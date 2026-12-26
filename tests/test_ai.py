import base64
from types import SimpleNamespace

import openai
import pytest

from gesture_control.ai import AIError, Assistant


class FakeClient:
    def __init__(self, result):
        self.responses = self
        self.result = result

    def create(self, **request):
        self.request = request
        if isinstance(self.result, Exception):
            raise self.result
        return SimpleNamespace(output_text=self.result)


def test_sends_the_picture_and_returns_text():
    client = FakeClient(" A cat. ")
    assert Assistant(model="some-model", client=client).ask(b"jpeg bytes") == "A cat."
    text, image = client.request["input"][0]["content"]
    assert client.request["model"] == "some-model"
    assert client.request["store"] is False
    assert text["type"] == "input_text"
    header, data = image["image_url"].split(",")
    assert header == "data:image/jpeg;base64"
    assert base64.b64decode(data) == b"jpeg bytes"


def test_missing_key_is_explained(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(AIError, match="OPENAI_API_KEY"):
        Assistant().ask(b"x")


@pytest.mark.parametrize(
    "error, words",
    [
        (openai.AuthenticationError, "rejected the API key"),
        (openai.RateLimitError, "quota"),
        (openai.NotFoundError, "--model"),
        (openai.APIConnectionError, "internet"),
    ],
)
def test_api_failures_are_readable(error, words):
    # Skip the constructor: it needs a response object that differs between SDK versions.
    failure = error.__new__(error)
    with pytest.raises(AIError, match=words):
        Assistant(client=FakeClient(failure)).ask(b"x")


def test_empty_answer_is_an_error():
    with pytest.raises(AIError, match="empty"):
        Assistant(client=FakeClient("")).ask(b"x")
