"""What the application needs from the outside world.

Adapters in `infrastructure` implement these protocols. Nothing here knows
about HTTP, SQL or any AI vendor.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from liubovi.domain.account import Account
from liubovi.domain.agent import Agent
from liubovi.domain.conversation import Conversation, Message
from liubovi.domain.exercise import Exercise
from liubovi.domain.language import BaseLanguage, Language, Level
from liubovi.domain.lexicon import Entry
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


class ReferenceDictionary(Protocol):
    """Where words, forms and pronunciations come from. Never a language model."""

    async def find(self, query: str, language: Language, base: BaseLanguage) -> Entry | None:
        """Definitions come in English; grammatical labels, in the base language."""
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
        self, query: str, language: Language, base_language: BaseLanguage
    ) -> Entry | None: ...
    async def save(self, entry: Entry) -> None: ...
    async def recent(
        self, language: Language, base_language: BaseLanguage, limit: int
    ) -> list[Entry]: ...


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
