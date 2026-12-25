"""Voice calls with GPT-Live: the model hears and speaks by itself, with no text in between."""

from typing import Any

import openai

from liubovi.application.ports import CallVoice, Prompt
from liubovi.domain.errors import ProviderFailed
from liubovi.domain.language import Language
from liubovi.infrastructure.llm.openai_compatible import describe

_NATIVE = [
    CallVoice("bossa", Language.PORTUGUESE, "feminine"),
    CallVoice("tempo", Language.PORTUGUESE, "masculine"),
    CallVoice("brise", Language.FRENCH, "feminine"),
    CallVoice("sillage", Language.FRENCH, "masculine"),
    CallVoice("senda", Language.SPANISH, "feminine"),
    CallVoice("lino", Language.SPANISH, "masculine"),
    CallVoice("luciernaga", Language.SPANISH, "feminine"),
    CallVoice("destello", Language.SPANISH, "masculine"),
    CallVoice("calandria", Language.SPANISH, "feminine"),
    CallVoice("hornero", Language.SPANISH, "masculine"),
    CallVoice("gleam", Language.ENGLISH, "feminine"),
    CallVoice("meridian", Language.ENGLISH, "masculine"),
    CallVoice("halo", Language.ENGLISH, "feminine"),
    CallVoice("vesper", Language.ENGLISH, "masculine"),
]
# These speak any language, and the speech synthesis of OpenAI has them too.
_ANY_LANGUAGE = [
    CallVoice(name)
    for name in (
        "marin", "cedar", "alloy", "ash", "ballad", "coral", "echo", "sage", "shimmer", "verse",
    )
]  # fmt: skip
_DEFAULT = "marin"

ONLY_IN_CALLS = frozenset(v.name for v in _NATIVE)


class OpenAILiveCalls:
    voices = [*_NATIVE, *_ANY_LANGUAGE]

    def __init__(self, client: openai.AsyncOpenAI, model: str) -> None:
        # Creating a session is charged: never do it twice for one call.
        self._client = client.with_options(max_retries=0)
        self._model = model

    async def start(
        self,
        prompt: Prompt,
        greeting: str,
        *,
        language: Language,
        voice: str,
        patient: bool,
        offer: str,
    ) -> str:
        history: list[Any] = [
            {
                "type": "message",
                "role": turn.role,
                "content": [
                    {
                        "type": "output_text" if turn.role == "assistant" else "input_text",
                        "text": turn.text,
                    }
                ],
            }
            for turn in prompt.turns
        ]
        history.append(
            {
                "type": "message",
                "role": "developer",
                "content": [{"type": "input_text", "text": greeting}],
            }
        )
        try:
            call = await self._client.live.create(
                session={
                    "model": self._model,
                    "instructions": prompt.system,
                    "input": history,
                    "audio": {"output": {"voice": self._voice(voice, language)}},
                    "speech_eagerness": "low" if patient else "medium",
                    "delegation": {"type": "client"},
                    # The browser can end the call and answer the model, not change the session.
                    "client": {
                        "data_channel": {
                            "allowed_client_events": ["session.close", "session.thinking.append"]
                        }
                    },
                },
                transport={"type": "webrtc", "sdp": offer},
            )
        except openai.APIError as error:
            raise ProviderFailed(f"OpenAI: {describe(error)}") from error
        return call.transport.sdp

    def _voice(self, wanted: str, language: Language) -> str:
        """The agent may have a voice from another speech service."""
        if any(v.name == wanted for v in self.voices):
            return wanted
        return next((v.name for v in _NATIVE if v.language is language), _DEFAULT)
