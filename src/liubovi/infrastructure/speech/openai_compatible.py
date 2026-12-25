from collections.abc import Collection

import openai

from liubovi.application.ports import Audio
from liubovi.domain.errors import ProviderFailed
from liubovi.domain.language import Language

_EXTENSIONS = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "mp4",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
}


class OpenAICompatibleTranscriber:
    def __init__(self, client: openai.AsyncOpenAI, model: str) -> None:
        self._client = client
        self._model = model

    async def transcribe(self, audio: Audio, language: Language) -> str:
        kind = audio.content_type.split(";")[0]
        name = f"recording.{_EXTENSIONS.get(kind, 'webm')}"
        try:
            result = await self._client.audio.transcriptions.create(
                model=self._model,
                file=(name, audio.data, kind),
                language=language.value.split("-")[0],
            )
        except openai.APIError as error:
            raise ProviderFailed(f"Speech recognition failed: {error.message}") from error
        return result.text


class OpenAICompatibleSpeaker:
    def __init__(
        self,
        client: openai.AsyncOpenAI,
        model: str,
        default_voice: str,
        unknown_voices: Collection[str] = (),
    ) -> None:
        self._client = client
        self._model = model
        self._default_voice = default_voice
        self._unknown = unknown_voices

    async def speak(self, text: str, voice: str) -> Audio:
        if not voice or voice in self._unknown:
            voice = self._default_voice
        try:
            response = await self._client.audio.speech.create(
                model=self._model,
                voice=voice,
                input=text,
                response_format="mp3",
            )
        except openai.APIError as error:
            raise ProviderFailed(f"Speech synthesis failed: {error.message}") from error
        return Audio(response.content, "audio/mpeg")
