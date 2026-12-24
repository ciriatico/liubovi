"""The vendors' SDKs against a fake server: what we send, and what we make of the answer."""

import json

import anthropic
import httpx2
import openai
import pytest

from liubovi.application.ports import Prompt, Turn
from liubovi.domain.errors import ProviderFailed
from liubovi.infrastructure.llm.claude import ClaudeModel
from liubovi.infrastructure.llm.openai_compatible import OpenAICompatibleModel

PROMPT = Prompt("be kind", [Turn("user", "hi")])


def server(sent, status, body):
    def handle(request):
        sent.append(json.loads(request.content))
        return httpx2.Response(status, json=body)

    return httpx2.AsyncClient(transport=httpx2.MockTransport(handle))


def claude(sent, text="hello", stop="end_turn", status=200):
    body = {
        "id": "m", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": [{"type": "text", "text": text}], "stop_reason": stop,
        "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
    }  # fmt: skip
    client = anthropic.AsyncAnthropic(
        api_key="k", max_retries=0, http_client=server(sent, status, body)
    )
    return ClaudeModel(client, "claude-opus-5-6")


def local(sent, text="hello", finish="stop"):
    message = {"role": "assistant", "content": text}
    body = {
        "id": "c", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{"index": 0, "finish_reason": finish, "message": message}],
    }  # fmt: skip
    client = openai.AsyncOpenAI(
        api_key="k", base_url="http://x/v1", max_retries=0, http_client=server(sent, 200, body)
    )
    return OpenAICompatibleModel(client, "Local", "m", {"reasoning_effort": "none"})


async def test_claude_request():
    sent = []
    assert await claude(sent).write(PROMPT, "claude-opus-5-6") == "hello"
    assert sent[0]["system"] == "be kind"
    assert sent[0]["output_config"] == {"effort": "low"}
    assert sent[0]["fallbacks"] == "default"


async def test_claude_options_stay_off_for_models_without_them():
    sent = []
    await claude(sent).write(PROMPT, "claude-haiku-4-5")
    assert not {"output_config", "fallbacks"} & sent[0].keys()


async def test_claude_json():
    sent = []
    answer = await claude(sent, '{"a": 1}').write_json(
        PROMPT, "claude-opus-5-6", {"type": "object"}
    )
    assert answer == {"a": 1}
    assert sent[0]["output_config"]["format"]["type"] == "json_schema"


@pytest.mark.parametrize("case", [{"stop": "refusal"}, {"status": 401}, {"text": " "}])
async def test_claude_failures(case):
    with pytest.raises(ProviderFailed):
        await claude([], **case).write(PROMPT, "claude-opus-5-6")


async def test_local_request_and_leaked_reasoning():
    sent = []
    text = await local(sent, "<think>hm</think>\n hello").write(PROMPT, "m")
    assert text == "hello"
    assert sent[0]["reasoning_effort"] == "none"
    assert sent[0]["messages"][0] == {"role": "system", "content": "be kind"}


async def test_local_failures():
    with pytest.raises(ProviderFailed):
        await local([], "half an ans", finish="length").write(PROMPT, "m")
    with pytest.raises(ProviderFailed):
        await local([], "not json").write_json(PROMPT, "m", {})
