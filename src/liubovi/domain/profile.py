from dataclasses import dataclass, field

from liubovi.domain.language import BaseLanguage, Language, Level


@dataclass(frozen=True)
class ModelRef:
    """Which provider runs a model. An empty model means the provider's default."""

    provider: str
    model: str = ""


@dataclass
class Profile:
    default_model: ModelRef
    name: str = ""
    base_language: BaseLanguage = BaseLanguage.PORTUGUESE
    levels: dict[Language, Level] = field(default_factory=dict)
    initiative_enabled: bool = True
    onboarded: bool = False
    # Every message the learner sends is checked in the background.
    corrections_enabled: bool = True
    # None means the default model.
    correction_model: ModelRef | None = None

    def level_in(self, language: Language) -> Level:
        return self.levels.get(language, Level.A2)
