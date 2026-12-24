from collections.abc import Sequence
from dataclasses import replace
from uuid import uuid4

from liubovi.application.agent_templates import agent_templates
from liubovi.application.ports import (
    AgentRepository,
    Clock,
    ConversationRepository,
    ProfileRepository,
)
from liubovi.domain.agent import Agent
from liubovi.domain.conversation import DEFAULT_BANTER, Conversation, check_group
from liubovi.domain.errors import InvalidInput
from liubovi.domain.language import BaseLanguage, Language, Level
from liubovi.domain.profile import Profile


class CommunityService:
    """The learner's profile and the agents around them."""

    def __init__(
        self,
        profiles: ProfileRepository,
        agents: AgentRepository,
        conversations: ConversationRepository,
        clock: Clock,
    ) -> None:
        self._profiles = profiles
        self._agents = agents
        self._conversations = conversations
        self._clock = clock

    async def profile(self) -> Profile:
        return await self._profiles.get()

    async def save_profile(self, profile: Profile) -> Profile:
        await self._profiles.save(profile)
        return profile

    async def onboard(
        self, name: str, base_language: BaseLanguage, levels: dict[Language, Level]
    ) -> Profile:
        """First run. The learner then creates their own agents."""
        if not levels:
            raise InvalidInput("Choose at least one language.")
        current = await self._profiles.get()
        if current.onboarded:
            raise InvalidInput("The profile has already been set up.")
        profile = replace(
            current, name=name.strip(), base_language=base_language, levels=levels, onboarded=True
        )
        return await self.save_profile(profile)

    async def agents(self) -> list[Agent]:
        return await self._agents.all()

    async def templates(self) -> list[Agent]:
        """Suggestions, in the languages being learned. Nothing is saved."""
        profile = await self._profiles.get()
        return [a for lang in profile.levels for a in agent_templates(lang, profile.base_language)]

    async def add_agent(self, agent: Agent) -> Agent:
        """A new agent always comes with its direct conversation."""
        await self._agents.save(agent)
        await self._conversations.save(
            Conversation(uuid4().hex, agent.name, [agent.id], self._clock.now())
        )
        return agent

    async def update_agent(self, agent: Agent) -> Agent:
        current = await self._agents.get(agent.id)
        groups = [c for c in await self._conversations.all() if agent.id in c.agent_ids]
        for group in (c for c in groups if c.is_group):
            others = [await self._agents.get(i) for i in group.agent_ids if i != agent.id]
            check_group([agent, *others])
        await self._agents.save(agent)
        if current.name != agent.name:
            for direct in (c for c in groups if not c.is_group):
                direct.title = agent.name
                await self._conversations.save(direct)
        return agent

    async def remove_agent(self, agent_id: str) -> None:
        """Also removes the direct conversation, and groups left with one agent."""
        await self._agents.get(agent_id)
        for conversation in await self._conversations.all():
            if agent_id not in conversation.agent_ids:
                continue
            conversation.agent_ids.remove(agent_id)
            if len(conversation.agent_ids) < 2:
                await self._conversations.delete(conversation.id)
            else:
                await self._conversations.save(conversation)
        await self._agents.delete(agent_id)

    async def create_group(
        self, title: str, agent_ids: Sequence[str], banter: int = DEFAULT_BANTER
    ) -> Conversation:
        group = Conversation(uuid4().hex, "", [], self._clock.now(), is_group=True)
        return await self._save_group(group, title, agent_ids, banter)

    async def update_group(
        self, conversation_id: str, title: str, agent_ids: Sequence[str], banter: int
    ) -> Conversation:
        group = await self._conversations.get(conversation_id)
        if not group.is_group:
            raise InvalidInput("This is not a group.")
        return await self._save_group(group, title, agent_ids, banter)

    async def _save_group(
        self, group: Conversation, title: str, agent_ids: Sequence[str], banter: int
    ) -> Conversation:
        members = [await self._agents.get(i) for i in dict.fromkeys(agent_ids)]
        check_group(members)
        group = replace(
            group,
            title=title.strip() or ", ".join(a.name for a in members),
            agent_ids=[a.id for a in members],
            banter=banter,
        )
        await self._conversations.save(group)
        return group

    async def remove_group(self, conversation_id: str) -> None:
        conversation = await self._conversations.get(conversation_id)
        if not conversation.is_group:
            raise InvalidInput("A direct conversation goes away with its agent.")
        await self._conversations.delete(conversation_id)
