import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass

from liubovi.application import prompts, schemas
from liubovi.application.model_access import ModelAccess
from liubovi.application.ports import (
    AgentRepository,
    Clock,
    ConversationRepository,
    Event,
    EventPublisher,
    MessageRepository,
    ProfileRepository,
    ReviewRepository,
    WordRepository,
)
from liubovi.domain.conversation import Message
from liubovi.domain.errors import LiuboviError
from liubovi.domain.language import Language
from liubovi.domain.review import OpenedWord, Review, mark_mistakes

log = logging.getLogger(__name__)

# How far back a check that failed is tried again.
RECENT = 20
CONTEXT = 4


@dataclass(frozen=True)
class ReviewedMessage:
    message: Message
    review: Review


class ReviewService:
    """Corrects the learner's messages without getting in the way of the conversation."""

    def __init__(
        self,
        reviews: ReviewRepository,
        words: WordRepository,
        conversations: ConversationRepository,
        messages: MessageRepository,
        agents: AgentRepository,
        profiles: ProfileRepository,
        models: ModelAccess,
        events: EventPublisher,
        clock: Clock,
    ) -> None:
        self._reviews = reviews
        self._words = words
        self._conversations = conversations
        self._messages = messages
        self._agents = agents
        self._profiles = profiles
        self._models = models
        self._events = events
        self._clock = clock
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def review_new(self, conversation_id: str) -> None:
        """Checks what the learner wrote lately and has not been checked yet."""
        async with self._locks[conversation_id]:
            profile = await self._profiles.get()
            if not profile.corrections_enabled:
                return
            try:
                conversation = await self._conversations.get(conversation_id)
                language = (await self._agents.get(conversation.agent_ids[0])).language
                history = await self._messages.latest(conversation_id, RECENT)
                done = {r.message_id for r in await self._reviews.of_conversation(conversation_id)}
                for index, message in enumerate(history):
                    if not message.from_learner or message.id in done:
                        continue
                    before = history[max(0, index - CONTEXT) : index]
                    data, model = await self._models.write_json(
                        prompts.review_message(message, before, profile, language),
                        schemas.REVIEW,
                        ref=profile.correction_model,
                    )
                    corrected, mistakes = schemas.parse_review(data)
                    review = Review(
                        message.id,
                        mark_mistakes(message.text, mistakes, corrected),
                        model,
                        self._clock.now(),
                    )
                    await self._reviews.save(review)
                    self._events.publish(
                        Event("review", {"conversation_id": conversation_id, "review": review})
                    )
            except LiuboviError as error:
                # Not worth interrupting a chat for. The next message tries again.
                log.warning("Could not check the messages of %s: %s", conversation_id, error)

    async def of_conversation(self, conversation_id: str) -> list[Review]:
        await self._conversations.get(conversation_id)
        return await self._reviews.of_conversation(conversation_id)

    async def to_go_over(self, limit: int = 100) -> list[ReviewedMessage]:
        """Messages with something to correct, newest first."""
        return [
            ReviewedMessage(await self._messages.get(review.message_id), review)
            for review in await self._reviews.pending(limit)
        ]

    async def dismiss(self, message_id: str) -> None:
        await self._reviews.dismiss(message_id)

    async def opened_words(self, limit: int = 60) -> list[OpenedWord]:
        return await self._words.latest(limit)

    async def forget_word(self, language: Language, headword: str) -> None:
        await self._words.delete(language, headword)
