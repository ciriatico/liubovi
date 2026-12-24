import json
import re
from typing import Any
from urllib.parse import quote

import httpx2

from liubovi.domain.errors import ProviderFailed
from liubovi.domain.language import BaseLanguage, Language
from liubovi.domain.lexicon import Entry, Example, PartOfSpeech, Sense
from liubovi.infrastructure.wiktionary.inflections import tables
from liubovi.infrastructure.wiktionary.labels import label

BASE_URL = "https://kaikki.org"
MAX_SENSES = 6
MAX_EXAMPLES = 2
MAX_EXAMPLE_LENGTH = 160

_FOLDERS = {
    Language.PORTUGUESE: "Portuguese",
    Language.RUSSIAN: "Russian",
    Language.POLISH: "Polish",
    Language.FRENCH: "French",
    Language.ENGLISH: "English",
}
_OLD = {"obsolete", "archaic", "dated", "historical", "Middle"}
_GRAMMAR = (
    "imperfective", "perfective", "masculine", "feminine", "neuter",
    "animate", "inanimate", "animal-not-person", "person",
)  # fmt: skip
_STRESS = "\u0301"

Json = dict[str, Any]


class KaikkiWiktionary:
    """The English Wiktionary, as extracted and published by kaikki.org.

    Definitions are in English whatever the base language; labels follow it.
    """

    def __init__(self, client: httpx2.AsyncClient) -> None:
        self._client = client

    async def find(self, query: str, language: Language, base: BaseLanguage) -> Entry | None:
        if language is Language.RUSSIAN:
            query = query.replace(_STRESS, "")
        # Queries come in lower case; names of people and places need the capital.
        for word in dict.fromkeys([query, query.capitalize()]):
            if words := await self._fetch(word, language):
                break
        else:
            return None
        own = [w for w in words if _senses(w)]
        lemmas = _lemmas(words, language, ("form_of",) if own else ("form_of", "alt_of"))
        if not own and lemmas:
            # Nothing but an inflected form ("idę"): show the word it comes from ("iść").
            word, *lemmas = lemmas
            own = [w for w in await self._fetch(word, language) if _senses(w)]
        if not own:
            return None
        return _entry(query, own, language, base, [x for x in lemmas if x != own[0]["word"]])

    async def _fetch(self, word: str, language: Language) -> list[Json]:
        path = "/".join(quote(part, safe="") for part in (word[0], word[:2], word))
        url = f"{BASE_URL}/dictionary/{_FOLDERS[language]}/meaning/{path}.jsonl"
        try:
            response = await self._client.get(url)
            if response.status_code == 404:
                return []
            response.raise_for_status()
            return [json.loads(line) for line in response.text.splitlines() if line.strip()]
        except (httpx2.HTTPError, ValueError) as error:
            raise ProviderFailed("Wiktionary could not be reached.") from error


def _senses(word: Json) -> list[Json]:
    """The current meanings, without the ones that only point to another word."""
    current = [
        s
        for s in word.get("senses", [])
        if s.get("glosses") and not s.get("form_of") and not s.get("alt_of")
    ]
    return [s for s in current if not _OLD & set(s.get("tags", []))] or current


def _lemmas(words: list[Json], language: Language, links: tuple[str, ...]) -> list[str]:
    targets = [
        target["word"]
        for word in words
        for sense in word.get("senses", [])
        for link in links
        for target in sense.get(link, [])
        if " " not in target["word"]
    ]
    if language is Language.RUSSIAN:
        targets = [t.replace(_STRESS, "") for t in targets]
    return list(dict.fromkeys(targets))


def _entry(
    query: str, words: list[Json], language: Language, base: BaseLanguage, see_also: list[str]
) -> Entry:
    # A letter of the alphabet matters less than the word spelled like it ("я", "a").
    words = sorted(words, key=_is_letter)
    parts: list[PartOfSpeech] = []
    for word in words:
        part = _part(word, language, base)
        # Wiktionary splits by etymology; what matters here is the word class.
        twin = next((p for p in parts if _same_word(p, part)), None)
        if twin is None:
            parts.append(part)
            twin = part
        elif not twin.inflections:
            twin.inflections.extend(part.inflections)
        room = MAX_SENSES - len(twin.senses)
        twin.senses.extend(_sense(s) for s in _senses(word)[:room])
    title = words[0]["word"]
    return Entry(
        query=query,
        headword=_headword(words[0]),
        language=language,
        base_language=base,
        pronunciation=_pronunciation(words, language),
        parts_of_speech=parts,
        synonyms=_synonyms(words),
        see_also=see_also,
        source_url=f"https://en.wiktionary.org/wiki/{quote(title)}#{_FOLDERS[language]}",
    )


def _part(word: Json, language: Language, base: BaseLanguage) -> PartOfSpeech:
    return PartOfSpeech(
        name=label(base, word["pos"]),
        grammar=_grammar(word, base),
        senses=[],
        inflections=tables(word.get("forms", []), word["word"], word["pos"], language, base),
    )


def _same_word(one: PartOfSpeech, other: PartOfSpeech) -> bool:
    """Same class and same forms. "жать" (жму) and "жать" (жну) stay apart."""
    if one.name != other.name:
        return False
    if one.inflections and other.inflections:
        return one.inflections == other.inflections
    return one.grammar == other.grammar


def _is_letter(word: Json) -> bool:
    return word["pos"] in ("character", "symbol") or all(
        "letter" in s["glosses"][-1] for s in _senses(word)
    )


def _headword(word: Json) -> str:
    canonical = (f["form"] for f in word.get("forms", []) if "canonical" in f.get("tags", []))
    return next(canonical, word["word"])


def _grammar(word: Json, base: BaseLanguage) -> str:
    forms = word.get("forms", [])
    tags = set(_senses(word)[0].get("tags", []))
    for form in forms:
        if "canonical" in form.get("tags", []):
            tags |= set(form["tags"])
    notes = [label(base, t) for t in _GRAMMAR if t in tags]
    for aspect in ("perfective", "imperfective"):
        partners = [f["form"] for f in forms if f.get("tags") == [aspect] and "source" not in f]
        if partners:
            notes.append(f"{label(base, aspect)}: {', '.join(partners)}")
    return ", ".join(notes)


def _pronunciation(words: list[Json], language: Language) -> str:
    sounds = [s for w in words for s in w.get("sounds", []) if s.get("ipa")]
    sounds = [s for s in sounds if not _OLD & set(s.get("tags", []))]
    if language is Language.PORTUGUESE:
        sounds.sort(key=lambda s: "Brazil" not in s.get("tags", []))
    return sounds[0]["ipa"] if sounds else ""


def _sense(sense: Json) -> Sense:
    *parents, gloss = sense["glosses"]
    # A sub-sense may only make sense next to its parent ("to make" > "to create").
    if parents and len(parents[-1]) <= 40:
        gloss = f"{parents[-1].rstrip(':')}: {gloss}"
    examples = [
        e
        for e in sense.get("examples", [])
        if e.get("text")
        and len(e["text"]) <= MAX_EXAMPLE_LENGTH
        and not re.search(r"\n", e["text"])
    ]
    # Made-up examples are simpler than literary quotations.
    examples.sort(key=lambda e: e.get("type") != "example")
    return Sense(
        gloss, [Example(e["text"], e.get("translation", "")) for e in examples[:MAX_EXAMPLES]]
    )


def _synonyms(words: list[Json]) -> list[str]:
    found = [
        s["word"]
        for word in words
        for owner in (word, *_senses(word))
        for s in owner.get("synonyms", [])
        if s.get("word") and not _OLD & set(s.get("tags", []))
    ]
    return list(dict.fromkeys(found))[:8]
