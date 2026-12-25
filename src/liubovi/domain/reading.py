"""How hard a text is to read, measured on the text itself.

Two signals: how much of it the most common words of the language already cover, and how long
its sentences are. The weights and the limits come from comparing news stories in the seven
languages with simplified versions of themselves: the score puts 20 of 21 pairs in the right
order. It tells easier news from harder news. It is not a CEFR level.
"""

import re
from collections.abc import Mapping, Sequence
from enum import StrEnum
from statistics import mean

from liubovi.domain.language import Language, Level

MIN_WORDS = 60
# Families of words that a learner would know at three moments of the way.
_VOCABULARIES = (1200, 2500, 5000)
_SENTENCE_WEIGHT = 0.5
_EASY_UP_TO, _HARD_FROM = 22, 27
# The endings of these languages spread each word over many forms, some missing from the lists.
_HARDER_TO_COUNT = {Language.RUSSIAN: 7, Language.POLISH: 7}


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


_SUITED = {
    Level.A1: Difficulty.EASY,
    Level.A2: Difficulty.EASY,
    Level.B1: Difficulty.MEDIUM,
    Level.B2: Difficulty.MEDIUM,
    Level.C1: Difficulty.HARD,
    Level.C2: Difficulty.HARD,
}


def distance(found: Difficulty | None, level: Level | None) -> float:
    """How far a text is from the ones that suit a learner: 0 is best. Rough, like the bands."""
    if level is None:
        return 0
    if found is None:
        return 1.5  # Behind the ones known to be close, ahead of the ones known to be far.
    bands = list(Difficulty)
    return abs(bands.index(found) - bands.index(_SUITED[level]))


def difficulty(
    paragraphs: Sequence[str], language: Language, ranks: Mapping[str, int]
) -> Difficulty | None:
    """`ranks` says how common each word is: 1 for the most common one. None for short texts."""
    sentences = [
        s for p in paragraphs for s in re.split(r"(?<=[.!?…])\s+", p) if len(s.split()) > 2
    ]
    words = [w for s in sentences for w in _words_to_know(s)]
    if len(words) < MIN_WORDS:
        return None
    covered = mean(
        sum(ranks.get(w, size + 1) <= size for w in words) / len(words) for size in _VOCABULARIES
    )
    length = mean(len(s.split()) for s in sentences)
    score = 100 * (1 - covered) + _SENTENCE_WEIGHT * length - _HARDER_TO_COUNT.get(language, 0)
    if score < _EASY_UP_TO:
        return Difficulty.EASY
    return Difficulty.HARD if score > _HARD_FROM else Difficulty.MEDIUM


def _words_to_know(sentence: str) -> list[str]:
    """Without the names of people and places: capitals that are not at the start."""
    words = re.findall(r"[^\W\d_]+", sentence)
    return [w.lower() for i, w in enumerate(words) if len(w) > 1 and not (i > 0 and w[0].isupper())]
