from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from liubovi.domain.errors import InvalidInput
from liubovi.domain.language import Language, Level


class ExerciseKind(StrEnum):
    WRITING = "writing"
    TRANSLATION = "translation"
    FILL_GAPS = "fill_gaps"


@dataclass(frozen=True)
class Mistake:
    excerpt: str
    correction: str
    explanation: str


@dataclass(frozen=True)
class Correction:
    score: int
    corrected_text: str
    feedback: str
    mistakes: list[Mistake] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not 0 <= self.score <= 100:
            raise InvalidInput("A score goes from 0 to 100.")


@dataclass
class Exercise:
    id: str
    teacher_id: str
    language: Language
    level: Level
    kind: ExerciseKind
    title: str
    instructions: str
    content: str
    created_at: datetime
    answer: str = ""
    correction: Correction | None = None

    def submit(self, answer: str) -> None:
        if self.correction:
            raise InvalidInput("This exercise has already been corrected.")
        if not answer.strip():
            raise InvalidInput("The answer cannot be empty.")
        self.answer = answer.strip()

    def correct(self, correction: Correction) -> None:
        if not self.answer:
            raise InvalidInput("There is no answer to correct.")
        self.correction = correction
