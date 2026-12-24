import json
import re
from typing import Any

import openai

from liubovi.application.ports import Prompt
from liubovi.domain.errors import ProviderFailed

_THINKING = re.compile(r"<think>.*?</think>", re.DOTALL)


class OpenAICompatibleModel:
    """OpenAI, and every local server that speaks its API (Ollama, LM Studio, vLLM...)."""

    def __init__(
        self,
        client: openai.AsyncOpenAI,
        label: str,
        default_model: str,
        options: dict[str, Any] | None = None,
    ) -> None:
        self._client = client
        self._label = label
        self._options = options or {}
        self.default_model = default_model

    async def write(self, prompt: Prompt, model: str) -> str:
        return await self._ask(prompt, model)

    async def write_json(
        self, prompt: Prompt, model: str, schema: dict[str, Any]
    ) -> dict[str, Any]:
        text = await self._ask(
            prompt,
            model,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "answer", "strict": True, "schema": schema},
            },
        )
        try:
            return json.loads(text)
        except json.JSONDecodeError as error:
            raise ProviderFailed(f"{self._label} answered in an unexpected format.") from error

    async def list_models(self) -> list[str]:
        try:
            return sorted([m.id async for m in self._client.models.list()])
        except openai.APIError as error:
            raise ProviderFailed(f"{self._label}: {_describe(error)}") from error

    async def _ask(self, prompt: Prompt, model: str, **extra: Any) -> str:
        messages: list[Any] = [{"role": "system", "content": prompt.system}]
        messages += [{"role": t.role, "content": t.text} for t in prompt.turns]
        try:
            response = await self._client.chat.completions.create(
                model=model, messages=messages, **self._options, **extra
            )
        except openai.APIError as error:
            raise ProviderFailed(f"{self._label}: {_describe(error)}") from error
        choice = response.choices[0] if response.choices else None
        if choice is None or choice.finish_reason in ("length", "content_filter"):
            reason = choice.finish_reason if choice else "no choices"
            raise ProviderFailed(f"{self._label} stopped without an answer ({reason}).")
        # Some local models print their reasoning inside the answer.
        text = _THINKING.sub("", choice.message.content or "").strip()
        if not text:
            raise ProviderFailed(f"{self._label} sent an empty answer.")
        return text


def _describe(error: openai.APIError) -> str:
    match error:
        case openai.AuthenticationError():
            return "the API key was rejected."
        case openai.NotFoundError():
            return "this model does not exist or is not available to you."
        case openai.RateLimitError():
            return "rate limit reached, or no credit left."
        case openai.APITimeoutError():
            return "the request timed out."
        case openai.APIConnectionError():
            return "could not connect."
        case _:
            return error.message
