from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import httpx2

from liubovi.application.ports import Audio, CallVoice, FoundArticle, FoundHeadline, Prompt
from liubovi.domain.errors import InvalidInput, ProviderFailed
from liubovi.domain.language import Language
from liubovi.domain.news import Source
from liubovi.infrastructure.wiktionary.kaikki import KaikkiWiktionary


class FakeModel:
    default_model = "fake-1"

    def __init__(self) -> None:
        self.prompts: list[Prompt] = []
        self.models: list[str] = []
        self.failing = False
        self.json: dict[str, Any] = {}
        self.on_write: Callable[[], Any] | None = None

    async def write(self, prompt: Prompt, model: str) -> str:
        self._record(prompt, model)
        if self.on_write:
            hook, self.on_write = self.on_write, None
            await hook()
        return f"reply {len(self.prompts)}"

    async def write_json(self, prompt: Prompt, model: str, schema: dict[str, Any]):
        self._record(prompt, model)
        # Translations: one key per text, as the schema asks.
        return self.json or {key: f"pt {key}" for key in schema["required"]}

    async def list_models(self) -> list[str]:
        return ["fake-1"]

    def _record(self, prompt: Prompt, model: str) -> None:
        self.prompts.append(prompt)
        self.models.append(model)
        if self.failing:
            raise ProviderFailed("down")


class FakeSpeech:
    async def transcribe(self, audio, language) -> str:
        return f"heard in {language}"

    async def speak(self, text: str, voice: str) -> Audio:
        return Audio(text.encode(), "audio/mpeg")


class FakeCalls:
    voices = [CallVoice("bossa", Language.PORTUGUESE, "feminine"), CallVoice("marin")]

    def __init__(self) -> None:
        self.started: list[dict[str, Any]] = []

    async def start(self, prompt: Prompt, greeting: str, **how: Any) -> str:
        self.started.append({"prompt": prompt, "greeting": greeting, **how})
        return f"answer to {how['offer']}"


class FakeVocabulary:
    async def ranks(self, language) -> dict[str, int]:
        return {"common": 1}


class FakeNews:
    """Titles by address of the feed. The ones without any do not answer."""

    def __init__(self, clock: "FakeClock") -> None:
        self.titles: dict[str, list[str]] = {}
        self.articles: dict[str, list[str]] = {}
        self.excerpts: dict[str, list[str]] = {}
        self.fetched: list[str] = []
        self._clock = clock

    async def headlines(self, source: Source) -> list[FoundHeadline]:
        if source.url not in self.titles:
            raise ProviderFailed("down")
        return [
            FoundHeadline(
                title,
                "",
                f"https://news.example/{title}",
                self._clock.now(),
                self.excerpts.get(title, []),
            )
            for title in self.titles[source.url]
        ]

    async def find_source(self, address: str) -> Source:
        raise InvalidInput("No news feed was found there.")

    async def article(self, url: str, title: str) -> FoundArticle:
        self.fetched.append(url)
        if url not in self.articles:
            raise ProviderFailed("refused")
        return FoundArticle(self.articles[url], f"{url}.jpg")


class FakeClock:
    def __init__(self) -> None:
        self._now = datetime(2026, 1, 1, 12, tzinfo=UTC)

    def now(self) -> datetime:
        self._now += timedelta(milliseconds=1)
        return self._now

    def advance(self, **delta: float) -> None:
        self._now += timedelta(**delta)


FIXTURES = Path(__file__).parent / "fixtures"
FOLDERS = {"Polish", "Russian", "French", "Italian", "Spanish", "Portuguese", "English"}
OWN_FOLDERS = {"język polski", "Русский", "Français", "Italiano", "Español", "Português"}


def wiktionary() -> KaikkiWiktionary:
    """The real adapter, reading extracts of real pages from disk."""

    def serve(request: httpx2.Request) -> httpx2.Response:
        parts = unquote(request.url.path).split("/")
        file = FIXTURES / f"{parts[2]}-{parts[-1]}"
        assert parts[2] in (FOLDERS if parts[1] == "dictionary" else OWN_FOLDERS)
        return (
            httpx2.Response(200, text=file.read_text()) if file.exists() else httpx2.Response(404)
        )

    async def base_form(word: str, language: Language) -> str:
        return {"idącymi": "iść"}.get(word, word)

    return KaikkiWiktionary(httpx2.AsyncClient(transport=httpx2.MockTransport(serve)), base_form)
