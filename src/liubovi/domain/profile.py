from dataclasses import dataclass, field
from enum import StrEnum

from liubovi.domain.language import BaseLanguage, Language, Level


class Definitions(StrEnum):
    """The language the dictionary explains words in."""

    BASE = "base"  # Translated into the base language.
    WORD = "word"  # The language of the word itself.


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
    definitions: Definitions = Definitions.BASE

    def level_in(self, language: Language) -> Level:
        return self.levels.get(language, Level.A2)
