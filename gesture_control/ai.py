"""Ask GPT about a screenshot."""

from __future__ import annotations

import base64
import os

DEFAULT_MODEL = "gpt-6.2-sol"
DEFAULT_PROMPT = (
    "This is a screenshot of a video I am watching. If I have drawn on it with bright "
    "freehand lines, focus on what I marked. Explain what it shows and the most useful "
    "insight about it. Use plain text, at most 90 words."
)


class AIError(Exception):
    """A failure with a message fit to show on screen."""


class Assistant:
    def __init__(self, model: str | None = None, prompt: str | None = None, client=None):
        self.model = model or os.environ.get("GESTURE_AI_MODEL") or DEFAULT_MODEL
        self.prompt = prompt or DEFAULT_PROMPT
        self._client = client

    @property
    def ready(self) -> bool:
        return self._client is not None or bool(os.environ.get("OPENAI_API_KEY"))

    def ask(self, jpeg: bytes) -> str:
        if not self.ready:
            raise AIError("No OpenAI key. Set OPENAI_API_KEY and start the app again.")
        import openai

        if self._client is None:
            self._client = openai.OpenAI(timeout=60, max_retries=1)
        image = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
        try:
            response = self._client.responses.create(
                model=self.model,
                store=False,
                input=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "input_text", "text": self.prompt},
                            {"type": "input_image", "image_url": image, "detail": "auto"},
                        ],
                    }
                ],
            )
        except openai.AuthenticationError as error:
            raise AIError("OpenAI rejected the API key. Check OPENAI_API_KEY.") from error
        except openai.RateLimitError as error:
            raise AIError("OpenAI says you are out of quota or asking too fast.") from error
        except (openai.NotFoundError, openai.PermissionDeniedError) as error:
            raise AIError(
                f"Your key cannot use the model {self.model}. Choose another with --model."
            ) from error
        except openai.APIConnectionError as error:
            raise AIError("Could not reach OpenAI. Check your internet connection.") from error
        except openai.OpenAIError as error:
            raise AIError(f"OpenAI returned an error: {error}") from error
        text = (response.output_text or "").strip()
        if not text:
            raise AIError("The AI sent back an empty answer. Try again.")
        return text
