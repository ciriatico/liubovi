"""What a conversation leaves behind to go over later: corrections and words looked up."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from difflib import SequenceMatcher

from liubovi.domain.conversation import Message
from liubovi.domain.exercise import Mistake
from liubovi.domain.language import Language
from liubovi.domain.news import Headline


@dataclass(frozen=True)
class Piece:
    """A stretch of a message. `correction` is None where nothing is wrong."""

    text: str
    correction: str | None = None
    explanation: str = ""


@dataclass(frozen=True)
class Review:
    """A message of the learner after being checked. Its pieces, joined, are the message."""

    message_id: str
    pieces: list[Piece]
    reviewed_by: str
    created_at: datetime
    # The learner took it off the list: already learned, or a wrong correction.
    dismissed: bool = False

    @property
    def has_mistakes(self) -> bool:
        return any(p.correction is not None for p in self.pieces)


@dataclass(frozen=True)
class OpenedWord:
    """A word the learner clicked on in a conversation or in the news."""

    language: Language
    headword: str
    # As it was written there.
    form: str
    gloss: str
    opened_at: datetime
    # Where it was. Neither, when that has been deleted since.
    message: Message | None = None
    headline: Headline | None = None


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def _rewritten(text: str, corrected: str, start: int, end: int) -> str | None:
    """What a stretch of the text became in the corrected one, when the two can be told apart."""
    before, after = (list(re.finditer(r"\w+", t)) for t in (text, corrected))
    inside = [i for i, m in enumerate(before) if m.start() < end and m.end() > start]
    if not inside:
        return None
    first, last = inside[0], inside[-1] + 1
    a, b = ([m.group().casefold() for m in words] for words in (before, after))
    found: list[int] = []
    for kind, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if i2 <= first or i1 >= last:
            continue
        if kind == "equal":
            found += range(j1 + max(first - i1, 0), j1 + min(last, i2) - i1)
        elif first <= i1 and i2 <= last:
            found += range(j1, j2)
        else:
            return None  # The change goes beyond the stretch: no telling what belongs to it.
    return corrected[after[found[0]].start() : after[found[-1]].end()] if found else None


def mark_mistakes(text: str, mistakes: Sequence[Mistake], corrected: str = "") -> list[Piece]:
    """Places each mistake in the text.

    Models, above all small ones, report mistakes in words that nobody wrote, or
    "correct" something to itself. Those have no place in the text and are left out,
    and so is what only changes capitals or punctuation: this is a chat.

    They also quote two words and give only the new one ("mon sœur" -> "ma"). The whole
    corrected text, which they get right more often, says what should be there.
    """
    found: list[tuple[int, int, Mistake]] = []
    for mistake in mistakes:
        excerpt, correction = mistake.excerpt.strip(), mistake.correction.strip()
        if not excerpt or _words(excerpt) == _words(correction):
            continue
        for match in re.finditer(rf"(?<!\w){re.escape(excerpt)}(?!\w)", text, re.IGNORECASE):
            start, end = match.span()
            if all(end <= s or start >= e for s, e, _ in found):
                found.append((start, end, mistake))
                break
    pieces: list[Piece] = []
    position = 0
    for start, end, mistake in sorted(found, key=lambda f: f[0]):
        if start > position:
            pieces.append(Piece(text[position:start]))
        correction = mistake.correction.strip()
        rewritten = _rewritten(text, corrected, start, end)
        if rewritten and _words(rewritten) not in (_words(correction), _words(text[start:end])):
            correction = rewritten
        pieces.append(Piece(text[start:end], correction, mistake.explanation.strip()))
        position = end
    if position < len(text):
        pieces.append(Piece(text[position:]))
    return pieces
