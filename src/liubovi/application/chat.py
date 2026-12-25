import asyncio
import logging
import re
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from liubovi.application import prompts
from liubovi.application.model_access import ModelAccess
from liubovi.application.ports import (
    AgentRepository,
    Audio,
    AudioStore,
    Clock,
    ConversationRepository,
    Event,
    EventPublisher,
    MessageRepository,
    ProfileRepository,
    SpeechToText,
    TextToSpeech,
    WordRepository,
)
from liubovi.domain.agent import Agent
from liubovi.domain.conversation import (
    DEFAULT_BANTER,
    Conversation,
    Message,
    choose_responders,
    next_speaker,
    who_takes_initiative,
)
from liubovi.domain.errors import (
    InvalidInput,
    LiuboviError,
    NotFound,
    ProviderFailed,
    ProviderUnavailable,
)

log = logging.getLogger(__name__)

HISTORY = 40
# Between two agents: time to read along, and to step in.
BANTER_PAUSE_SECONDS = 4
# Words looked up by the learner, offered to an agent that writes first.
WORDS_TO_BRING_BACK = 3
INITIATIVE_BACKOFF = timedelta(minutes=15)


def _without_name(text: str) -> str:
    """Small models copy the "[Name]" that marks each speaker in a group."""
    return re.sub(r"^\s*\[[^\]\n]{1,60}\]:?\s*", "", text) or text


@dataclass(frozen=True)
class ConversationSummary:
    conversation: Conversation
    last_message: Message | None
    unread: int


class ChatService:
    def __init__(
        self,
        conversations: ConversationRepository,
        messages: MessageRepository,
        agents: AgentRepository,
        profiles: ProfileRepository,
        audio: AudioStore,
        words: WordRepository,
        models: ModelAccess,
        events: EventPublisher,
        clock: Clock,
        speech_to_text: SpeechToText | None = None,
        text_to_speech: TextToSpeech | None = None,
        pause: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._conversations = conversations
        self._messages = messages
        self._agents = agents
        self._profiles = profiles
        self._audio = audio
        self._words = words
        self._models = models
        self._events = events
        self._clock = clock
        self._stt = speech_to_text
        self._tts = text_to_speech
        self._pause = pause
        # One writer at a time per conversation, so replies come in order.
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._answered: dict[str, str] = {}
        self._initiative_paused_until: dict[str, datetime] = {}

    # --- Reading ---

    async def all(self) -> list[ConversationSummary]:
        summaries = []
        for conversation in await self._conversations.all():
            latest = await self._messages.latest(conversation.id, 1)
            summaries.append(
                ConversationSummary(
                    conversation,
                    latest[-1] if latest else None,
                    await self._messages.count_unread(conversation),
                )
            )
        return sorted(
            summaries,
            key=lambda s: (s.last_message or s.conversation).created_at,
            reverse=True,
        )

    async def history(self, conversation_id: str, limit: int = 200) -> list[Message]:
        await self._conversations.get(conversation_id)
        return await self._messages.latest(conversation_id, limit)

    async def mark_read(self, conversation_id: str) -> None:
        conversation = await self._conversations.get(conversation_id)
        conversation.read_at = self._clock.now()
        await self._conversations.save(conversation)

    # --- Learner's messages ---

    async def send_text(self, conversation_id: str, text: str) -> Message:
        await self._conversations.get(conversation_id)
        return await self._add(conversation_id, None, text.strip())

    async def send_audio(self, conversation_id: str, audio: Audio) -> Message:
        if not self._stt:
            raise ProviderUnavailable("Speech recognition is not configured.")
        conversation = await self._conversations.get(conversation_id)
        agents = await self._members(conversation)
        text = await self._stt.transcribe(audio, agents[0].language)
        if not text.strip():
            raise ProviderFailed("No speech was recognised in the recording.")
        audio_id = uuid4().hex
        await self._audio.save(audio_id, audio)
        return await self._add(conversation_id, None, text.strip(), audio_id=audio_id)

    async def write_down(self, conversation_id: str, text: str, by_agent: bool) -> Message:
        """Something said in a call. It was already answered there, and already heard."""
        conversation = await self._conversations.get(conversation_id)
        agent = (await self._members(conversation))[0] if by_agent else None
        message = await self._add(conversation_id, agent, text.strip())
        await self.mark_read(conversation_id)
        return message

    # --- Agents' messages ---

    async def reply(self, conversation_id: str) -> None:
        """Answers whatever the learner said last. Failures become events.

        Messages sent in a burst are answered together: by the time the second
        call gets the lock, the first has already covered the latest message.
        """
        async with self._locks[conversation_id]:
            conversation = await self._conversations.get(conversation_id)
            agents = await self._members(conversation)
            history = await self._messages.latest(conversation_id, HISTORY)
            last = next((m for m in reversed(history) if m.from_learner), None)
            if last is None or self._answered.get(conversation_id) == last.id:
                return
            for agent in choose_responders(agents, history):
                if await self._answer_as(agent, conversation, agents):
                    self._answered[conversation_id] = last.id
            if self._answered.get(conversation_id) == last.id:
                await self._banter(conversation, agents, conversation.banter)

    async def retry(self, conversation_id: str, agent_id: str) -> None:
        """Another attempt by an agent whose reply failed."""
        async with self._locks[conversation_id]:
            conversation = await self._conversations.get(conversation_id)
            agents = await self._members(conversation)
            agent = next((a for a in agents if a.id == agent_id), None)
            if agent is None:
                raise NotFound("This agent is not in the conversation.")
            await self._answer_as(agent, conversation, agents)

    async def carry_on(self, conversation_id: str) -> None:
        """The learner asks the agents of a group to keep talking among themselves."""
        lock = self._locks[conversation_id]
        if lock.locked():
            return  # They already are.
        async with lock:
            conversation = await self._conversations.get(conversation_id)
            if not conversation.is_group:
                raise InvalidInput("Only groups can talk among themselves.")
            agents = await self._members(conversation)
            await self._banter(conversation, agents, conversation.banter or DEFAULT_BANTER)

    async def _banter(self, conversation: Conversation, agents: list[Agent], turns: int) -> None:
        """Agents answer each other, until `turns` run out or the learner says something."""
        if not conversation.is_group:
            return
        before = await self._last_from_learner(conversation.id)
        for turn in range(turns):
            await self._pause(BANTER_PAUSE_SECONDS)
            if await self._last_from_learner(conversation.id) != before:
                return
            speaker = next_speaker(agents, await self._messages.latest(conversation.id, HISTORY))
            closing = turn == turns - 1
            if not speaker or not await self._answer_as(
                speaker, conversation, agents, among_agents=True, closing=closing
            ):
                return

    async def _last_from_learner(self, conversation_id: str) -> str | None:
        history = await self._messages.latest(conversation_id, HISTORY)
        return next((m.id for m in reversed(history) if m.from_learner), None)

    async def take_initiatives(self) -> int:
        """Lets agents write first where it is due. Returns how many did."""
        profile = await self._profiles.get()
        if not (profile.onboarded and profile.initiative_enabled):
            return 0
        written = 0
        for conversation in await self._conversations.all():
            if self._clock.now() < self._initiative_paused_until.get(
                conversation.id, datetime.min.replace(tzinfo=self._clock.now().tzinfo)
            ):
                continue
            try:
                written += await self._open(conversation)
            except NotFound:
                continue  # Deleted while we were iterating.
            except LiuboviError as error:
                log.warning("Opener failed in %s: %s", conversation.id, error)
                self._initiative_paused_until[conversation.id] = (
                    self._clock.now() + INITIATIVE_BACKOFF
                )
        return written

    async def _open(self, conversation: Conversation) -> bool:
        async with self._locks[conversation.id]:
            agents = await self._members(conversation)
            history = await self._messages.latest(conversation.id, HISTORY)
            agent = who_takes_initiative(agents, history, self._clock.now())
            if agent is None:
                return False
            profile = await self._profiles.get()
            others = [a for a in agents if a.id != agent.id]
            words = await self._words.take_to_bring_back(agent.language, WORDS_TO_BRING_BACK)
            text = await self._models.write(
                prompts.chat_opener(agent, others, profile, history, words), agent
            )
            await self._add(conversation.id, agent, _without_name(text), initiative=True)
            await self._banter(conversation, agents, conversation.banter)
            return True

    async def _answer_as(
        self,
        agent: Agent,
        conversation: Conversation,
        agents: list[Agent],
        among_agents: bool = False,
        closing: bool = False,
    ) -> bool:
        where = {"conversation_id": conversation.id, "agent_id": agent.id}
        self._events.publish(Event("typing", where))
        try:
            # Read again so that, in a group, each agent sees the previous one's answer.
            history = await self._messages.latest(conversation.id, HISTORY)
            others = [a for a in agents if a.id != agent.id]
            profile = await self._profiles.get()
            if among_agents:
                prompt = prompts.chat_banter(agent, others, profile, history, closing)
            else:
                prompt = prompts.chat_reply(agent, others, profile, history)
            text = await self._models.write(prompt, agent)
            await self._add(conversation.id, agent, _without_name(text))
            return True
        except LiuboviError as error:
            log.warning("Reply by %s failed: %s", agent.id, error)
            self._events.publish(Event("reply_failed", {**where, "reason": str(error)}))
        except Exception:
            log.exception("Reply by %s crashed", agent.id)
            self._events.publish(Event("reply_failed", {**where, "reason": ""}))
        return False

    async def _add(
        self,
        conversation_id: str,
        agent: Agent | None,
        text: str,
        audio_id: str | None = None,
        initiative: bool = False,
    ) -> Message:
        message = Message(
            id=uuid4().hex,
            conversation_id=conversation_id,
            author_id=agent.id if agent else None,
            author_name=agent.name if agent else (await self._profiles.get()).name,
            text=text,
            created_at=self._clock.now(),
            audio_id=audio_id,
            initiative=initiative,
        )
        await self._messages.add(message)
        self._events.publish(Event("message", {"message": message}))
        return message

    async def _members(self, conversation: Conversation) -> list[Agent]:
        return [await self._agents.get(agent_id) for agent_id in conversation.agent_ids]

    # --- Audio ---

    async def audio_of(self, message_id: str) -> Audio:
        """The recording of a message, or the agent's voice reading it."""
        message = await self._messages.get(message_id)
        audio_id = message.audio_id or f"speech-{message.id}"
        if stored := await self._audio.find(audio_id):
            return stored
        if message.from_learner:
            raise NotFound("This message has no recording.")
        if not self._tts:
            raise ProviderUnavailable("Speech synthesis is not configured.")
        try:
            voice = (await self._agents.get(message.author_id or "")).voice
        except NotFound:
            voice = ""
        audio = await self._tts.speak(message.text, voice)
        await self._audio.save(audio_id, audio)
        return audio
