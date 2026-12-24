import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from itertools import takewhile

from liubovi.domain.agent import Agent
from liubovi.domain.errors import InvalidInput

GROUP_REPLIES = 2
DEFAULT_BANTER = 3
MAX_BANTER = 12


@dataclass(frozen=True)
class Message:
    id: str
    conversation_id: str
    # None = written by the learner.
    author_id: str | None
    # Kept with the message so that history survives the agent being deleted.
    author_name: str
    text: str
    created_at: datetime
    audio_id: str | None = None
    # True when the agent wrote first instead of answering.
    initiative: bool = False

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise InvalidInput("A message cannot be empty.")

    @property
    def from_learner(self) -> bool:
        return self.author_id is None


@dataclass
class Conversation:
    id: str
    title: str
    agent_ids: list[str]
    created_at: datetime
    is_group: bool = False
    read_at: datetime | None = None
    # How many messages the agents of a group exchange with each other after
    # answering the learner, or after one of them writes first.
    banter: int = 0

    def __post_init__(self) -> None:
        if not 0 <= self.banter <= MAX_BANTER:
            raise InvalidInput(f"Agents exchange from 0 to {MAX_BANTER} messages at a time.")


def check_group(agents: Sequence[Agent]) -> None:
    if len(agents) < 2:
        raise InvalidInput("A group needs at least two agents.")
    if len({a.language for a in agents}) > 1:
        raise InvalidInput("Everyone in a group must speak the same language.")
    if len({a.name.casefold() for a in agents}) < len(agents):
        raise InvalidInput("Two agents in a group cannot share a name.")


def choose_responders(agents: Sequence[Agent], history: Sequence[Message]) -> list[Agent]:
    """Who answers what the learner has just said.

    Anyone @mentioned answers. Otherwise the agents that have been quiet the
    longest do, so a group rotates without everybody talking at once.
    """
    if len(agents) <= 1:
        return list(agents)
    pending = list(takewhile(lambda m: m.from_learner, reversed(history)))
    mentioned = _mentioned(agents, " ".join(m.text for m in pending))
    return mentioned or quietest_first(agents, history)[:GROUP_REPLIES]


def next_speaker(agents: Sequence[Agent], history: Sequence[Message]) -> Agent | None:
    """Who carries on when agents talk among themselves: whoever was called, or the quietest."""
    last = history[-1] if history else None
    others = [a for a in agents if last is None or a.id != last.author_id]
    called = _mentioned(others, last.text) if last else []
    return next(iter(called or quietest_first(others, history)), None)


def _mentioned(agents: Sequence[Agent], text: str) -> list[Agent]:
    names = {name.casefold() for name in re.findall(r"@(\w[\w'-]*)", text)}
    return [a for a in agents if a.name.casefold() in names]


def quietest_first(agents: Sequence[Agent], history: Sequence[Message]) -> list[Agent]:
    last_spoke = {m.author_id: i for i, m in enumerate(history)}
    return sorted(agents, key=lambda a: last_spoke.get(a.id, -1))


def who_takes_initiative(
    agents: Sequence[Agent], history: Sequence[Message], now: datetime
) -> Agent | None:
    """The agent that should write first now, if any.

    An opener the learner has not answered blocks the next one, even if other
    agents answered it: they never pile up messages (nor the cost of generating
    them) while the learner is away.
    """
    if any(m.initiative for m in takewhile(lambda m: not m.from_learner, reversed(history))):
        return None
    for agent in quietest_first(agents, history):
        interval = agent.initiative_interval
        if interval and (not history or now - history[-1].created_at >= interval):
            return agent
    return None
