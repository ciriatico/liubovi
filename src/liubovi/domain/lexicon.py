from dataclasses import dataclass, field

from liubovi.domain.language import Language


@dataclass(frozen=True)
class Example:
    text: str
    translation: str


@dataclass(frozen=True)
class Sense:
    definition: str
    examples: list[Example] = field(default_factory=list)


@dataclass(frozen=True)
class InflectionTable:
    """One tense of a verb, one number of a noun... rows are (label, form)."""

    title: str
    rows: list[tuple[str, str]]


@dataclass(frozen=True)
class PartOfSpeech:
    name: str
    grammar: str
    senses: list[Sense]
    inflections: list[InflectionTable] = field(default_factory=list)


@dataclass(frozen=True)
class Entry:
    query: str
    headword: str
    language: Language
    # The language of the definitions and of the grammatical labels.
    explained_in: Language
    pronunciation: str
    parts_of_speech: list[PartOfSpeech]
    synonyms: list[str]
    # Other words this one can be a form of ("дома": also a form of "дом").
    see_also: list[str]
    source_url: str
    # The model that translated the definitions. Empty when they are the original ones.
    translated_by: str = ""


def normalize_query(word: str) -> str:
    return " ".join(word.split()).casefold().replace("’", "'")
