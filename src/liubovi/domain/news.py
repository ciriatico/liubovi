"""The news a learner reads, and the editor who chooses it."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from itertools import chain, zip_longest

from liubovi.domain.errors import InvalidInput
from liubovi.domain.language import Language
from liubovi.domain.profile import ModelRef
from liubovi.domain.reading import Difficulty

MAX_SOURCES = 12
MAX_INTEREST = 10


@dataclass(frozen=True)
class Source:
    name: str
    url: str


@dataclass
class Editor:
    """An agent that reads the headlines and picks the ones the learner would like."""

    name: str = "Nina"
    # The reader, in their own words.
    likes: str = ""
    avoids: str = ""
    # None = whatever the profile uses by default.
    model: ModelRef | None = None
    # Languages that are not here use the suggested sources.
    sources: dict[Language, list[Source]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name:
            raise InvalidInput("The editor needs a name.")
        if any(len(sources) > MAX_SOURCES for sources in self.sources.values()):
            raise InvalidInput(f"Choose up to {MAX_SOURCES} sources for each language.")


@dataclass(frozen=True)
class Headline:
    id: str
    language: Language
    source: str
    title: str
    summary: str
    url: str
    published_at: datetime
    # Why the editor picked it. None when it was not picked.
    reason: str | None = None
    # How much it should interest the reader, up to MAX_INTEREST. None if nobody could tell.
    interest: int | None = None
    read_at: datetime | None = None
    # None until its text has been read, or when it is too short to tell.
    difficulty: Difficulty | None = None
    # Where the site has its picture. It is only ever shown from there, never copied.
    image: str = ""


def share_out(headlines: Iterable[Headline], limit: int | None = None) -> list[Headline]:
    """The newest of each source in turns, so that the busiest one does not take every place."""
    by_source: defaultdict[str, list[Headline]] = defaultdict(list)
    for headline in sorted(headlines, key=lambda h: h.published_at, reverse=True):
        by_source[headline.source].append(headline)
    rounds = chain.from_iterable(zip_longest(*by_source.values()))
    return [h for h in rounds if h is not None][:limit]
