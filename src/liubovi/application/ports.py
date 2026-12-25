"""What the application needs from the outside world.

Adapters in `infrastructure` implement these protocols. Nothing here knows
about HTTP, SQL or any AI vendor.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from liubovi.domain.account import Account
from liubovi.domain.agent import Agent
from liubovi.domain.conversation import Conversation, Message
from liubovi.domain.exercise import Exercise
from liubovi.domain.language import BaseLanguage, Language, Level
from liubovi.domain.lexicon import Entry
from liubovi.domain.news import Editor, Headline, Source
from liubovi.domain.profile import Profile
from liubovi.domain.review import OpenedWord, Review

# --- AI -------------------------------------------------------------------


@dataclass(frozen=True)
class Turn:
    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True)
class Prompt:
    system: str
    turns: list[Turn]


class LanguageModel(Protocol):
    default_model: str

    async def write(self, prompt: Prompt, model: str) -> str: ...

    async def write_json(
        self, prompt: Prompt, model: str, schema: dict[str, Any]
    ) -> dict[str, Any]: ...

    async def list_models(self) -> list[str]: ...


class LanguageModels(Protocol):
    def get(self, provider: str) -> LanguageModel:
        """Raises ProviderUnavailable when the provider is not configured."""
        ...

    def names(self) -> list[str]: ...


@dataclass(frozen=True)
class Audio:
    data: bytes
    content_type: str


class SpeechToText(Protocol):
    async def transcribe(self, audio: Audio, language: Language) -> str: ...


class TextToSpeech(Protocol):
    async def speak(self, text: str, voice: str) -> Audio: ...


@dataclass(frozen=True)
class CallVoice:
    name: str
    # None = speaks any language.
    language: Language | None = None
    presentation: Literal["feminine", "masculine"] | None = None


class VoiceCalls(Protocol):
    """A model that listens and speaks, connected to the browser over WebRTC."""

    voices: Sequence[CallVoice]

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
        """Takes the browser's session description (SDP) and gives the model's.

        `patient` waits longer before taking a pause for the end of a sentence.
        A voice it does not have becomes a default one for the language.
        """
        ...


class ReferenceDictionary(Protocol):
    """Where words, forms and pronunciations come from. Never a language model."""

    async def find(self, query: str, language: Language, labels: Language) -> Entry | None:
        """Definitions come in English; grammatical labels, in the language asked for."""
        ...

    async def find_native(self, query: str, language: Language) -> Entry | None:
        """Everything in the language of the word itself."""
        ...


@dataclass(frozen=True)
class FoundHeadline:
    title: str
    summary: str
    url: str
    published_at: datetime
    # What the feed itself has of the text. Often nothing, or only the beginning.
    excerpt: list[str] = field(default_factory=list)
    # The address of its picture, if there is one.
    image: str = ""


@dataclass(frozen=True)
class FoundArticle:
    paragraphs: list[str]
    image: str = ""


class NewsReader(Protocol):
    async def headlines(self, source: Source) -> list[FoundHeadline]: ...

    async def find_source(self, address: str) -> Source:
        """Raises InvalidInput when there is no feed there."""
        ...

    async def article(self, url: str, title: str) -> FoundArticle:
        """The paragraphs of the article, without its title."""
        ...


class Vocabulary(Protocol):
    async def ranks(self, language: Language) -> Mapping[str, int]:
        """How common each word is: 1 for the most common one, all its forms alike."""
        ...


# --- Persistence ----------------------------------------------------------


class ProfileRepository(Protocol):
    async def get(self) -> Profile: ...
    async def save(self, profile: Profile) -> None: ...


class AgentRepository(Protocol):
    async def all(self) -> list[Agent]: ...
    async def get(self, agent_id: str) -> Agent: ...
    async def save(self, agent: Agent) -> None: ...
    async def delete(self, agent_id: str) -> None: ...


class ConversationRepository(Protocol):
    async def all(self) -> list[Conversation]: ...
    async def get(self, conversation_id: str) -> Conversation: ...
    async def save(self, conversation: Conversation) -> None: ...
    async def delete(self, conversation_id: str) -> None: ...


class MessageRepository(Protocol):
    async def add(self, message: Message) -> None: ...
    async def get(self, message_id: str) -> Message: ...
    async def latest(self, conversation_id: str, limit: int) -> list[Message]:
        """The newest messages, oldest first."""
        ...

    async def count_unread(self, conversation: Conversation) -> int: ...


class EntryRepository(Protocol):
    async def find(
        self, query: str, language: Language, explained_in: Language
    ) -> Entry | None: ...
    async def save(self, entry: Entry) -> None: ...
    async def recent(self, language: Language, limit: int) -> list[Entry]: ...


class EditorRepository(Protocol):
    async def get(self) -> Editor: ...
    async def save(self, editor: Editor) -> None: ...


@dataclass(frozen=True)
class Story:
    """A headline with its text, as far as it is known."""

    headline: Headline
    # What the feed has of it, and the whole of it, from its page.
    excerpt: list[str] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)


class HeadlineRepository(Protocol):
    """Only the news on the screen now, and the addresses of what was read lately."""

    async def get(self, headline_id: str) -> Story: ...
    async def all(self, language: Language) -> list[Story]:
        """The editor's picks first, in order, and then the others, newest first."""
        ...

    async def replace(self, language: Language, stories: list[Story]) -> None:
        """These take the place of all the others of that language. The picks come in order."""
        ...

    async def update(self, story: Story) -> None:
        """Nothing happens if it is no longer there."""
        ...

    async def mark_read(self, headline: Headline, now: datetime) -> None: ...
    async def read(self, language: Language) -> dict[str, datetime]:
        """Address -> when it was read, whether it is still on the screen or not."""
        ...

    async def forget_read(self, before: datetime) -> None: ...


class ExerciseRepository(Protocol):
    async def all(self) -> list[Exercise]: ...
    async def get(self, exercise_id: str) -> Exercise: ...
    async def save(self, exercise: Exercise) -> None: ...


class ReviewRepository(Protocol):
    async def save(self, review: Review) -> None: ...
    async def of_conversation(self, conversation_id: str) -> list[Review]: ...
    async def pending(self, limit: int) -> list[Review]:
        """With mistakes and not dismissed, newest message first."""
        ...

    async def dismiss(self, message_id: str) -> None: ...


class WordRepository(Protocol):
    async def save(self, word: OpenedWord) -> None:
        """One per headword: opening it again only updates it."""
        ...

    async def latest(self, limit: int) -> list[OpenedWord]: ...
    async def delete(self, language: Language, headword: str) -> None: ...
    async def take_to_bring_back(self, language: Language, limit: int) -> list[OpenedWord]:
        """The ones taken the fewest times, latest first. Counts them as taken."""
        ...


class AudioStore(Protocol):
    async def save(self, audio_id: str, audio: Audio) -> None: ...
    async def find(self, audio_id: str) -> Audio | None: ...


# --- Accounts -------------------------------------------------------------


class AccountRepository(Protocol):
    """Sessions are known by the hash of their token, never by the token."""

    async def all(self) -> list[Account]: ...
    async def get(self, account_id: str) -> Account: ...
    async def save(self, account: Account) -> None: ...
    async def delete(self, account_id: str) -> None: ...
    async def open_session(self, token_hash: str, account_id: str, now: datetime) -> None: ...
    async def of_session(self, token_hash: str, since: datetime) -> Account | None: ...
    async def close_session(self, token_hash: str) -> None: ...
    async def close_sessions(self, account_id: str) -> None: ...


class PasswordHasher(Protocol):
    async def hash(self, password: str) -> str: ...
    async def matches(self, password: str, stored: str) -> bool: ...


class Spaces(Protocol):
    """Everything an account owns, kept apart from the other accounts."""

    async def profile(self, account_id: str) -> Profile: ...
    async def prepare(
        self,
        account_id: str,
        name: str,
        base_language: BaseLanguage,
        levels: dict[Language, Level],
    ) -> None: ...
    async def erase(self, account_id: str) -> None: ...


# --- Everything else ------------------------------------------------------


@dataclass(frozen=True)
class Event:
    type: Literal["message", "typing", "reply_failed", "review"]
    data: dict[str, Any] = field(default_factory=dict)


class EventPublisher(Protocol):
    def publish(self, event: Event) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
