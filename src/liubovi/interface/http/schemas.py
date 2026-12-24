from pydantic import BaseModel, Field

from liubovi.domain.agent import Agent, Role
from liubovi.domain.conversation import DEFAULT_BANTER, MAX_BANTER
from liubovi.domain.exercise import ExerciseKind
from liubovi.domain.language import BaseLanguage, Language, Level
from liubovi.domain.profile import ModelRef, Profile


class ModelRefBody(BaseModel):
    provider: str = Field(min_length=1, max_length=40)
    model: str = Field("", max_length=200)

    def to_domain(self) -> ModelRef:
        return ModelRef(self.provider, self.model.strip())


class OnboardingBody(BaseModel):
    name: str = Field("", max_length=60)
    base_language: BaseLanguage
    levels: dict[Language, Level]


class NewAccountBody(OnboardingBody):
    password: str = Field("", max_length=200)


class PasswordBody(BaseModel):
    password: str = Field("", max_length=200)


class ChangePasswordBody(BaseModel):
    current: str = Field("", max_length=200)
    new: str = Field("", max_length=200)


class ProfileBody(OnboardingBody):
    default_model: ModelRefBody
    initiative_enabled: bool
    corrections_enabled: bool = True
    correction_model: ModelRefBody | None = None

    def to_domain(self, onboarded: bool) -> Profile:
        return Profile(
            default_model=self.default_model.to_domain(),
            name=self.name.strip(),
            base_language=self.base_language,
            levels=self.levels,
            initiative_enabled=self.initiative_enabled,
            onboarded=onboarded,
            corrections_enabled=self.corrections_enabled,
            correction_model=self.correction_model.to_domain() if self.correction_model else None,
        )


class AgentBody(BaseModel):
    name: str = Field(max_length=40)
    role: Role
    language: Language
    personality: str = Field(max_length=2000)
    interests: list[str] = Field(max_length=20)
    goals: str = Field("", max_length=2000)
    instructions: str = Field("", max_length=4000)
    voice: str = Field("", max_length=80)
    initiative_minutes: int = Field(0, ge=0, le=60 * 24 * 30)
    model: ModelRefBody | None = None

    def to_domain(self, agent_id: str) -> Agent:
        values = self.model_dump(exclude={"model", "interests"})
        return Agent(
            id=agent_id,
            interests=[i.strip() for i in self.interests if i.strip()],
            model=self.model.to_domain() if self.model else None,
            **values,
        )


class GroupBody(BaseModel):
    title: str = Field("", max_length=80)
    agent_ids: list[str] = Field(max_length=8)
    banter: int = Field(DEFAULT_BANTER, ge=0, le=MAX_BANTER)


class TextBody(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class WordBody(BaseModel):
    word: str = Field(min_length=1, max_length=80)
    language: Language


class RetryBody(BaseModel):
    agent_id: str


class ExerciseBody(BaseModel):
    teacher_id: str
    kind: ExerciseKind
    topic: str = Field("", max_length=300)


class AnswerBody(BaseModel):
    answer: str = Field(max_length=8000)
