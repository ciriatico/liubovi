import json
from typing import Any

import anthropic

from liubovi.application.ports import Prompt
from liubovi.domain.errors import ProviderFailed

MAX_TOKENS = 16_000

# Models that can hand a request declined by their safety classifiers over to
# another model, inside the same call. Others reject the parameter.
_WITH_FALLBACKS = {
    "claude-fable-5-2",
    "claude-fable-5-1",
    "claude-opus-5-6",
    "claude-opus-5-5",
    "claude-opus-5",
    "claude-sonnet-5-6",
    "claude-sonnet-5-5",
}
_WITH_EFFORT = _WITH_FALLBACKS | {"claude-haiku-5-5"}


class ClaudeModel:
    def __init__(self, client: anthropic.AsyncAnthropic, default_model: str) -> None:
        self._client = client
        self.default_model = default_model

    async def write(self, prompt: Prompt, model: str) -> str:
        return await self._ask(prompt, model, effort="low")

    async def write_json(
        self, prompt: Prompt, model: str, schema: dict[str, Any]
    ) -> dict[str, Any]:
        text = await self._ask(prompt, model, effort="medium", schema=schema)
        try:
            return json.loads(text)
        except json.JSONDecodeError as error:
            raise ProviderFailed("Claude answered in an unexpected format.") from error

    async def list_models(self) -> list[str]:
        try:
            return [m.id async for m in self._client.models.list()]
        except anthropic.APIError as error:
            raise ProviderFailed(f"Claude: {_describe(error)}") from error

    async def _ask(
        self, prompt: Prompt, model: str, effort: str, schema: dict[str, Any] | None = None
    ) -> str:
        output: dict[str, Any] = {}
        if model in _WITH_EFFORT:
            output["effort"] = effort
        if schema:
            output["format"] = {"type": "json_schema", "schema": schema}
        options: dict[str, Any] = {"output_config": output} if output else {}
        if model in _WITH_FALLBACKS:
            options |= {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        try:
            response = await self._client.beta.messages.create(
                model=model,
                max_tokens=MAX_TOKENS,
                system=prompt.system,
                messages=[{"role": t.role, "content": t.text} for t in prompt.turns],
                **options,
            )
        except anthropic.APIError as error:
            raise ProviderFailed(f"Claude: {_describe(error)}") from error
        if response.stop_reason != "end_turn":
            raise ProviderFailed(f"Claude stopped without an answer ({response.stop_reason}).")
        texts = [block.text for block in response.content if block.type == "text"]
        # With a schema, the JSON is the last text block.
        text = (texts[-1] if schema and texts else "".join(texts)).strip()
        if not text:
            raise ProviderFailed("Claude sent an empty answer.")
        return text


def _describe(error: anthropic.APIError) -> str:
    match error:
        case anthropic.AuthenticationError():
            return "the API key was rejected."
        case anthropic.NotFoundError():
            return "this model does not exist or is not available to you."
        case anthropic.RateLimitError():
            return "rate limit reached, try again in a moment."
        case anthropic.APITimeoutError():
            return "the request timed out."
        case anthropic.APIConnectionError():
            return "could not connect."
        case _:
            return error.message
