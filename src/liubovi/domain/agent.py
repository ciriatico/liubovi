from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

from liubovi.domain.errors import InvalidInput
from liubovi.domain.language import Language
from liubovi.domain.profile import ModelRef


class Role(StrEnum):
    COLLEAGUE = "colleague"
    TEACHER = "teacher"


@dataclass
class Agent:
    id: str
    name: str
    role: Role
    language: Language
    personality: str
    interests: list[str]
    # What the agent wants out of the conversations ("prepare me for a job interview").
    goals: str = ""
    # How to behave, in the learner's words. Wins over the defaults of the role.
    instructions: str = ""
    voice: str = ""
    # How long a conversation stays quiet before the agent writes first. 0 = never.
    initiative_minutes: int = 0
    # None = whatever the profile uses by default.
    model: ModelRef | None = None

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name:
            raise InvalidInput("An agent needs a name.")
        if any(c.isspace() for c in self.name):
            raise InvalidInput("Use a single word as the name, so that @mentions work.")
        if self.initiative_minutes < 0:
            raise InvalidInput("The initiative interval cannot be negative.")

    @property
    def initiative_interval(self) -> timedelta | None:
        return timedelta(minutes=self.initiative_minutes) if self.initiative_minutes else None
