"""The vendors' SDKs against a fake server: what we send, and what we make of the answer."""

import json

import anthropic
import httpx2
import openai
import pytest

from liubovi.application.ports import Prompt, Turn
from liubovi.domain.errors import ProviderFailed
from liubovi.domain.language import Language
from liubovi.infrastructure.llm.claude import ClaudeModel
from liubovi.infrastructure.llm.openai_compatible import OpenAICompatibleModel
from liubovi.infrastructure.speech.openai_compatible import OpenAICompatibleSpeaker
from liubovi.infrastructure.speech.openai_live import ONLY_IN_CALLS, OpenAILiveCalls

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


def calls(sent, status=201):
    body = {"session": {"id": "live_1"}, "transport": {"type": "webrtc", "sdp": "the answer"}}
    client = openai.AsyncOpenAI(api_key="k", http_client=server(sent, status, body))
    return OpenAILiveCalls(client, "gpt-live-1.2")


async def start_call(calls, language=Language.RUSSIAN, voice="", patient=True):
    prompt = Prompt("be Katya", [Turn("user", "hi"), Turn("assistant", "привет")])
    return await calls.start(
        prompt, "greet", language=language, voice=voice, patient=patient, offer="the offer"
    )


async def test_call_request():
    sent = []
    assert await start_call(calls(sent)) == "the answer"
    assert sent[0]["transport"] == {"type": "webrtc", "sdp": "the offer"}
    session = sent[0]["session"]
    assert (session["model"], session["instructions"]) == ("gpt-live-1.2", "be Katya")
    said = [(m["role"], m["content"][0]["type"], m["content"][0]["text"]) for m in session["input"]]
    assert said == [
        ("user", "input_text", "hi"),
        ("assistant", "output_text", "привет"),
        ("developer", "input_text", "greet"),
    ]
    assert session["speech_eagerness"] == "low"


@pytest.mark.parametrize(
    ("language", "wanted", "used"),
    [
        (Language.RUSSIAN, "", "marin"),
        (Language.RUSSIAN, "cedar", "cedar"),
        (Language.FRENCH, "", "brise"),
        (Language.FRENCH, "voice-of-another-service", "brise"),
    ],
)
async def test_call_voice(language, wanted, used):
    sent = []
    await start_call(calls(sent), language, wanted)
    assert sent[0]["session"]["audio"]["output"]["voice"] == used


async def test_a_call_that_fails_is_not_tried_again():
    sent = []
    with pytest.raises(ProviderFailed):
        await start_call(calls(sent, 500))
    assert len(sent) == 1


async def test_voices_of_calls_do_not_reach_speech_synthesis():
    sent = []
    client = openai.AsyncOpenAI(api_key="k", http_client=server(sent, 200, {}))
    speaker = OpenAICompatibleSpeaker(client, "tts", "alloy", ONLY_IN_CALLS)
    for voice in ("bossa", "", "coral"):
        await speaker.speak("oi", voice)
    assert [s["voice"] for s in sent] == ["alloy", "alloy", "coral"]
