from collections.abc import Sequence

from liubovi.application import prompts
from liubovi.application.ports import (
    AgentRepository,
    CallVoice,
    ConversationRepository,
    MessageRepository,
    ProfileRepository,
    VoiceCalls,
)
from liubovi.domain.conversation import Message
from liubovi.domain.errors import InvalidInput, ProviderUnavailable
from liubovi.domain.language import Level

# What the agent remembers of the chat when it picks up. The provider limits it too.
HISTORY = 40
HISTORY_CHARACTERS = 10_000

FLUENT = {Level.C1, Level.C2}


class CallService:
    """Spoken conversations, with the audio going straight from the browser to the model."""

    def __init__(
        self,
        conversations: ConversationRepository,
        messages: MessageRepository,
        agents: AgentRepository,
        profiles: ProfileRepository,
        calls: VoiceCalls | None = None,
    ) -> None:
        self._conversations = conversations
        self._messages = messages
        self._agents = agents
        self._profiles = profiles
        self._calls = calls

    @property
    def voices(self) -> Sequence[CallVoice] | None:
        """None when there is nobody to call through."""
        return self._calls.voices if self._calls else None

    async def start(self, conversation_id: str, offer: str) -> str:
        if not self._calls:
            raise ProviderUnavailable("Voice calls need OPENAI_API_KEY.")
        conversation = await self._conversations.get(conversation_id)
        if conversation.is_group:
            raise InvalidInput("Only one-to-one chats can become a call.")
        agent = await self._agents.get(conversation.agent_ids[0])
        profile = await self._profiles.get()
        history = _recent(await self._messages.latest(conversation_id, HISTORY))
        prompt, greeting = prompts.voice_call(agent, profile, history)
        return await self._calls.start(
            prompt,
            greeting,
            language=agent.language,
            voice=agent.voice,
            patient=profile.level_in(agent.language) not in FLUENT,
            offer=offer,
        )


def _recent(history: Sequence[Message]) -> list[Message]:
    """The end of the conversation, as far as it fits."""
    kept: list[Message] = []
    left = HISTORY_CHARACTERS
    for message in reversed(history):
        left -= len(message.text)
        if left < 0:
            break
        kept.append(message)
    return kept[::-1]
