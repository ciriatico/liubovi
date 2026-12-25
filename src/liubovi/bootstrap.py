"""Composition root: the only place that knows every concrete class."""

import asyncio
import shutil
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

import anthropic
import httpx2
import openai

from liubovi.application.accounts import AccountService
from liubovi.application.calls import CallService
from liubovi.application.chat import ChatService
from liubovi.application.community import CommunityService
from liubovi.application.dictionary import DictionaryService
from liubovi.application.model_access import ModelAccess
from liubovi.application.news import NewsService
from liubovi.application.ports import (
    Clock,
    LanguageModel,
    LanguageModels,
    NewsReader,
    ReferenceDictionary,
    SpeechToText,
    TextToSpeech,
    Vocabulary,
    VoiceCalls,
)
from liubovi.application.review import ReviewService
from liubovi.application.tutoring import TutoringService
from liubovi.config import Settings
from liubovi.domain.account import Account
from liubovi.domain.language import BaseLanguage, Language, Level
from liubovi.domain.profile import ModelRef, Profile
from liubovi.infrastructure.clock import SystemClock
from liubovi.infrastructure.events import InMemoryEventBus
from liubovi.infrastructure.llm.claude import ClaudeModel
from liubovi.infrastructure.llm.openai_compatible import OpenAICompatibleModel
from liubovi.infrastructure.llm.registry import ConfiguredModels
from liubovi.infrastructure.news.web import WebNews, refuse_private_addresses
from liubovi.infrastructure.passwords import ScryptHasher
from liubovi.infrastructure.persistence import accounts as accounts_db
from liubovi.infrastructure.persistence import repositories as sqlite
from liubovi.infrastructure.persistence.audio_files import FileAudioStore
from liubovi.infrastructure.persistence.database import open_database
from liubovi.infrastructure.speech.openai_compatible import (
    OpenAICompatibleSpeaker,
    OpenAICompatibleTranscriber,
)
from liubovi.infrastructure.speech.openai_live import ONLY_IN_CALLS, OpenAILiveCalls
from liubovi.infrastructure.vocabulary import FrequencyLists, base_form
from liubovi.infrastructure.wiktionary.kaikki import KaikkiWiktionary


@dataclass(frozen=True)
class Container:
    """The services of one account."""

    community: CommunityService
    chat: ChatService
    calls: CallService
    dictionary: DictionaryService
    news: NewsService
    review: ReviewService
    tutoring: TutoringService
    models: LanguageModels
    events: InMemoryEventBus
    can_transcribe: bool
    can_speak: bool
    # Work that goes on after a response. The set keeps the tasks from being collected.
    tasks: set[asyncio.Task[None]] = field(default_factory=set)


@dataclass(frozen=True)
class Outside:
    """The adapters that leave the machine. Tests replace them."""

    models: LanguageModels
    reference: ReferenceDictionary
    news: NewsReader
    vocabulary: Vocabulary
    speech_to_text: SpeechToText | None = None
    text_to_speech: TextToSpeech | None = None
    voice_calls: VoiceCalls | None = None
    pause: Callable[[float], Awaitable[None]] = asyncio.sleep


def connect_outside(settings: Settings) -> Outside:
    models: dict[str, LanguageModel] = {}
    if settings.local_base_url:
        effort = settings.local_reasoning_effort
        models["local"] = OpenAICompatibleModel(
            # Local models can be slow, above all while they load.
            openai.AsyncOpenAI(
                base_url=settings.local_base_url, api_key=settings.local_api_key, timeout=600
            ),
            "Local model",
            settings.local_model,
            {"reasoning_effort": effort} if effort else {},
        )
    if settings.anthropic_api_key:
        models["claude"] = ClaudeModel(
            anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key, timeout=180),
            settings.claude_model,
        )
    calls = None
    if settings.openai_api_key:
        client = openai.AsyncOpenAI(api_key=settings.openai_api_key, timeout=180)
        models["openai"] = OpenAICompatibleModel(client, "OpenAI", settings.openai_model)
        calls = OpenAILiveCalls(client.with_options(timeout=30), settings.voice_call_model)
    stt = _speech_client(settings, settings.stt_base_url)
    tts = _speech_client(settings, settings.tts_base_url)
    return Outside(
        ConfiguredModels(models),
        KaikkiWiktionary(
            httpx2.AsyncClient(timeout=20, headers={"User-Agent": "language-dictionary"}), base_form
        ),
        WebNews(
            httpx2.AsyncClient(
                timeout=20,
                headers={"User-Agent": "language-news-reader"},
                event_hooks={"request": [refuse_private_addresses]},
            )
        ),
        FrequencyLists(),
        OpenAICompatibleTranscriber(stt, settings.stt_model) if stt else None,
        OpenAICompatibleSpeaker(
            tts,
            settings.tts_model,
            settings.tts_voice,
            () if settings.tts_base_url else ONLY_IN_CALLS,
        )
        if tts
        else None,
        calls,
    )


def _speech_client(settings: Settings, base_url: str) -> openai.AsyncOpenAI | None:
    if base_url:
        # The OpenAI key never goes to another server.
        return openai.AsyncOpenAI(base_url=base_url, api_key="none", timeout=300)
    if settings.openai_api_key:
        return openai.AsyncOpenAI(api_key=settings.openai_api_key, timeout=120)
    return None


DATABASE, AUDIO = "liubovi.db", "audio"


@asynccontextmanager
async def build_container(
    settings: Settings, folder: Path, outside: Outside, clock: Clock
) -> AsyncIterator[Container]:
    db = await open_database(folder / DATABASE)
    try:
        profiles = sqlite.SqliteProfiles(db, ModelRef(settings.default_provider))
        agents = sqlite.SqliteAgents(db)
        conversations = sqlite.SqliteConversations(db)
        messages = sqlite.SqliteMessages(db)
        words = sqlite.SqliteWords(db)
        headlines = sqlite.SqliteHeadlines(db)
        events = InMemoryEventBus()
        access = ModelAccess(outside.models, profiles)
        container = Container(
            community=CommunityService(profiles, agents, conversations, clock),
            chat=ChatService(
                conversations=conversations,
                messages=messages,
                agents=agents,
                profiles=profiles,
                audio=FileAudioStore(folder / AUDIO),
                words=words,
                models=access,
                events=events,
                clock=clock,
                speech_to_text=outside.speech_to_text,
                text_to_speech=outside.text_to_speech,
                pause=outside.pause,
            ),
            calls=CallService(conversations, messages, agents, profiles, outside.voice_calls),
            dictionary=DictionaryService(
                sqlite.SqliteEntries(db),
                outside.reference,
                profiles,
                access,
                words,
                messages,
                headlines,
                clock,
            ),
            news=NewsService(
                sqlite.SqliteEditors(db),
                headlines,
                outside.news,
                outside.vocabulary,
                profiles,
                access,
                clock,
            ),
            review=ReviewService(
                reviews=sqlite.SqliteReviews(db),
                words=words,
                conversations=conversations,
                messages=messages,
                agents=agents,
                profiles=profiles,
                models=access,
                events=events,
                clock=clock,
            ),
            tutoring=TutoringService(sqlite.SqliteExercises(db), agents, profiles, access, clock),
            models=outside.models,
            events=events,
            can_transcribe=outside.speech_to_text is not None,
            can_speak=outside.text_to_speech is not None,
        )
        try:
            yield container
        finally:
            for task in list(container.tasks):
                task.cancel()
            await asyncio.gather(*container.tasks, return_exceptions=True)
    finally:
        await db.close()


class AccountSpaces:
    """One folder and one set of services per account, opened when first needed."""

    def __init__(self, settings: Settings, outside: Outside, clock: Clock) -> None:
        self._settings = settings
        self._outside = outside
        self._clock = clock
        self._folder = settings.data_dir / "accounts"
        self._open: dict[str, tuple[Container, AbstractAsyncContextManager[Container]]] = {}
        self._lock = asyncio.Lock()

    def folder(self, account_id: str) -> Path:
        return self._folder / account_id

    async def container(self, account_id: str) -> Container:
        async with self._lock:
            if account_id not in self._open:
                manager = build_container(
                    self._settings, self.folder(account_id), self._outside, self._clock
                )
                self._open[account_id] = (await manager.__aenter__(), manager)
            return self._open[account_id][0]

    async def profile(self, account_id: str) -> Profile:
        return await (await self.container(account_id)).community.profile()

    async def prepare(
        self,
        account_id: str,
        name: str,
        base_language: BaseLanguage,
        levels: dict[Language, Level],
    ) -> None:
        container = await self.container(account_id)
        await container.community.onboard(name, base_language, levels)

    async def erase(self, account_id: str) -> None:
        await self._close(account_id)
        await asyncio.to_thread(shutil.rmtree, self.folder(account_id), ignore_errors=True)

    async def close(self) -> None:
        for account_id in list(self._open):
            await self._close(account_id)

    async def _close(self, account_id: str) -> None:
        async with self._lock:
            _, manager = self._open.pop(account_id, (None, None))
            if manager:
                await manager.__aexit__(None, None, None)


@dataclass(frozen=True)
class Root:
    accounts: AccountService
    spaces: AccountSpaces


@asynccontextmanager
async def build_root(
    settings: Settings, outside: Outside | None = None, clock: Clock | None = None
) -> AsyncIterator[Root]:
    clock = clock or SystemClock()
    spaces = AccountSpaces(settings, outside or connect_outside(settings), clock)
    db = await open_database(settings.data_dir / "accounts.db", accounts_db.MIGRATIONS)
    try:
        repository = accounts_db.SqliteAccounts(db)
        await _adopt_data_from_before_accounts(settings, repository, spaces, clock)
        yield Root(AccountService(repository, spaces, ScryptHasher(), clock), spaces)
    finally:
        await spaces.close()
        await db.close()


async def _adopt_data_from_before_accounts(
    settings: Settings,
    accounts: accounts_db.SqliteAccounts,
    spaces: AccountSpaces,
    clock: Clock,
) -> None:
    """The app used to have a single user, right in the data folder: they become an account.

    The database moves last, so an interrupted move starts again where it stopped.
    """
    old = settings.data_dir / DATABASE
    if not old.exists():
        return
    # Opening and closing leaves everything in the main file, without a write-ahead log.
    db = await open_database(old)
    profile = await sqlite.SqliteProfiles(db, ModelRef(settings.default_provider)).get()
    await db.close()
    if not profile.onboarded:
        return
    account = next(iter(await accounts.all()), None) or Account(uuid4().hex, clock.now())
    folder = spaces.folder(account.id)
    if (folder / DATABASE).exists():
        # Never overwrite: this is not the unfinished move, but somebody's data.
        account = Account(uuid4().hex, clock.now())
        folder = spaces.folder(account.id)
    await accounts.save(account)
    folder.mkdir(parents=True, exist_ok=True)
    if (settings.data_dir / AUDIO).exists():
        (settings.data_dir / AUDIO).rename(folder / AUDIO)
    old.rename(folder / DATABASE)
