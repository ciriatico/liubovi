import json
import re
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import quote

import httpx2

from liubovi.domain.errors import ProviderFailed
from liubovi.domain.language import Language
from liubovi.domain.lexicon import Entry, Example, PartOfSpeech, Sense
from liubovi.infrastructure.wiktionary.inflections import italian_spelling, tables
from liubovi.infrastructure.wiktionary.labels import label

BASE_URL = "https://kaikki.org"
MAX_SENSES = 6
MAX_EXAMPLES = 2
MAX_EXAMPLE_LENGTH = 160

_ENGLISH_EDITION = {
    Language.PORTUGUESE: "dictionary/Portuguese",
    Language.RUSSIAN: "dictionary/Russian",
    Language.POLISH: "dictionary/Polish",
    Language.FRENCH: "dictionary/French",
    Language.ITALIAN: "dictionary/Italian",
    Language.SPANISH: "dictionary/Spanish",
    Language.ENGLISH: "dictionary/English",
}
_OWN_EDITIONS = {
    Language.PORTUGUESE: "ptwiktionary/Português",
    Language.RUSSIAN: "ruwiktionary/Русский",
    Language.POLISH: "plwiktionary/język polski",
    Language.FRENCH: "frwiktionary/Français",
    Language.ITALIAN: "itwiktionary/Italiano",
    Language.SPANISH: "eswiktionary/Español",
    Language.ENGLISH: "dictionary/English",
}
_OLD = {"obsolete", "archaic", "dated", "historical", "Middle"}
_GRAMMAR = (
    "imperfective", "perfective", "masculine", "feminine", "neuter",
    "animate", "inanimate", "animal-not-person", "person",
)  # fmt: skip
_STRESS = "\u0301"

Json = dict[str, Any]


class KaikkiWiktionary:
    """Wiktionary, as extracted and published by kaikki.org.

    The English edition has the forms of the words of every language, and definitions in
    English. For definitions in the word's own language, there is that language's edition.

    Many inflected forms have no page ("чувствительными"): `base_form` tells which word to try.
    """

    def __init__(
        self,
        client: httpx2.AsyncClient,
        base_form: Callable[[str, Language], Awaitable[str]],
    ) -> None:
        self._client = client
        self._base_form = base_form

    async def find(self, query: str, language: Language, labels: Language) -> Entry | None:
        words, see_also = await self._look_up(query, language, _ENGLISH_EDITION)
        if not words:
            return None
        return _entry(query, [(w, w) for w in words], language, labels, see_also, "en")

    async def find_native(self, query: str, language: Language) -> Entry | None:
        if language is Language.ENGLISH:
            return await self.find(query, language, language)
        forms, see_also = await self._look_up(query, language, _ENGLISH_EDITION)
        # The English edition knows more inflected forms: it says which word to look for.
        word = forms[0]["word"] if forms else query
        own, others = await self._look_up(word, language, _OWN_EDITIONS)
        if not own:
            return None
        pairs = _pair(own, sorted(forms, key=_is_letter), language)
        code = language.value.split("-")[0]
        return _entry(query, pairs, language, language, see_also or others, code)

    async def _look_up(
        self, query: str, language: Language, edition: dict[Language, str]
    ) -> tuple[list[Json], list[str]]:
        """The words with that spelling, and others that it can be a form of."""
        if language is Language.RUSSIAN:
            query = query.replace(_STRESS, "")
        # Queries come in lower case; names of people and places need the capital.
        words = await self._fetch_first(_spellings(query), edition[language])
        if not words:
            bases = await self._bases(query, language)
            words = await self._fetch_first(
                [s for base in bases if base != query for s in _spellings(base)], edition[language]
            )
        if not words:
            return [], []
        own = [w for w in words if _senses(w)]
        if (forms := _lemmas(words, language, ("form_of",))) and all(map(_is_marginal, own)):
            own = []  # "è" is a form of "essere" before it is the name of a letter.
        lemmas = forms if own else forms + _lemmas(words, language, ("alt_of",))
        lemmas = list(dict.fromkeys(lemmas))
        if not own and lemmas:
            # Nothing but an inflected form ("idę"): show the word it comes from ("iść").
            word, *lemmas = lemmas
            own = [w for w in await self._fetch(word, edition[language]) if _senses(w)]
        return own, [x for x in lemmas if own and x != own[0]["word"]]

    async def _bases(self, query: str, language: Language) -> list[str]:
        """What to look for when there is nothing under the query itself."""
        first, *others = query.split(" ")
        if others:  # In an expression, the verb usually comes first ("prend part").
            return [" ".join([await self._base_form(first, language), *others])]
        if language in (Language.FRENCH, Language.ITALIAN):
            # An article or a preposition may be stuck to it ("l'accordo").
            first = first.rpartition("'")[2] or first
        return [first, await self._base_form(first, language)]

    async def _fetch_first(self, spellings: list[str], dictionary: str) -> list[Json]:
        for word in dict.fromkeys(spellings):
            if words := await self._fetch(word, dictionary):
                return words
        return []

    async def _fetch(self, word: str, dictionary: str) -> list[Json]:
        path = "/".join(quote(part, safe="") for part in (word[0], word[:2], word))
        url = f"{BASE_URL}/{quote(dictionary)}/meaning/{path}.jsonl"
        try:
            response = await self._client.get(url)
            if response.status_code == 404:
                return []
            response.raise_for_status()
            return [json.loads(line) for line in response.text.splitlines() if line.strip()]
        except (httpx2.HTTPError, ValueError) as error:
            raise ProviderFailed("Wiktionary could not be reached.") from error


def _spellings(query: str) -> list[str]:
    """Queries come in lower case, but names need the capital. The French edition is the one
    that writes ’ where the others write '."""
    found = [query, query.capitalize()]
    return found + [s.replace("'", "’") for s in found if "'" in s]


def _pair(own: list[Json], forms: list[Json], language: Language) -> list[tuple[Json, Json]]:
    """Each word of the language's own edition with its twin in the English one, which has the
    forms. Among homonyms, the twin is the one with the most forms in common."""

    def spellings(word: Json) -> set[str]:
        return {f["form"].replace(_STRESS, "") for f in word.get("forms", [])}

    pairs = []
    for word in own:
        mine = spellings(word)
        in_common = {
            i: len(mine & spellings(f)) for i, f in enumerate(forms) if f["pos"] == word["pos"]
        }
        best = max(in_common, key=lambda i: in_common[i], default=None)
        # With no twin there are no forms: those of the other editions were never checked.
        twin = {"word": word["word"], "pos": word["pos"]} if best is None else forms[best]
        pairs.append((len(forms) if best is None else best, word, twin))
    pairs.sort(key=lambda p: p[0])
    return [(word, twin) for _, word, twin in pairs]


def _senses(word: Json) -> list[Json]:
    """The current meanings, without the ones that only point to another word."""
    current = [
        s
        for s in word.get("senses", [])
        if s.get("glosses")
        and not s.get("form_of")
        and not s.get("alt_of")
        and "definizione mancante" not in s["glosses"][-1]  # The Italian edition's "to do".
    ]
    return [s for s in current if not _OLD & set(s.get("tags", []))] or current


def _is_marginal(word: Json) -> bool:
    if _is_letter(word) or word["pos"] == "intj":
        return True
    return all(_OLD & set(s.get("tags", [])) for s in _senses(word))


def _lemmas(words: list[Json], language: Language, links: tuple[str, ...]) -> list[str]:
    targets = [
        # The extraction leaves "avere and (obsolete) havere" as "avere and".
        target["word"].removesuffix(" and")
        for word in words
        for sense in word.get("senses", [])
        for link in links
        for target in sense.get(link, [])
        # Several words are more often a note than a word, unless this is an expression too.
        if " " in word["word"] or " " not in target["word"].removesuffix(" and")
    ]
    if language is Language.RUSSIAN:
        targets = [t.replace(_STRESS, "") for t in targets]
    return list(dict.fromkeys(targets))


def _entry(
    query: str,
    words: list[tuple[Json, Json]],
    language: Language,
    labels: Language,
    see_also: list[str],
    edition: str,
) -> Entry:
    """`words` are pairs: where the definitions come from, and where the forms do."""
    # A letter of the alphabet matters less than the word spelled like it ("я", "a").
    words = sorted(words, key=lambda pair: _is_letter(pair[0]))
    parts: list[PartOfSpeech] = []
    for word, forms in words:
        part = _part(word["pos"], forms, language, labels)
        # Wiktionary splits by etymology; what matters here is the word class.
        twin = next((p for p in parts if _same_word(p, part)), None)
        if twin is None:
            parts.append(part)
            twin = part
        elif not twin.inflections:
            twin.inflections.extend(part.inflections)
        room = MAX_SENSES - len(twin.senses)
        twin.senses.extend(_sense(s) for s in _senses(word)[:room])
    defined, inflected = ([pair[i] for pair in words] for i in (0, 1))
    title = quote(defined[0]["word"])
    section = quote(
        (_ENGLISH_EDITION if edition == "en" else _OWN_EDITIONS)[language].split("/")[1]
    )
    return Entry(
        query=query,
        headword=_headword(inflected[0], language),
        language=language,
        explained_in=labels,
        pronunciation=_pronunciation(inflected, language) or _pronunciation(defined, language),
        parts_of_speech=parts,
        synonyms=_synonyms(defined),
        see_also=see_also,
        source_url=f"https://{edition}.wiktionary.org/wiki/{title}#{section}",
    )


def _part(pos: str, word: Json, language: Language, labels: Language) -> PartOfSpeech:
    return PartOfSpeech(
        name=label(labels, pos),
        grammar=_grammar(word, labels),
        senses=[],
        inflections=tables(word.get("forms", []), word["word"], pos, language, labels),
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


def _headword(word: Json, language: Language) -> str:
    canonical = (f["form"] for f in word.get("forms", []) if "canonical" in f.get("tags", []))
    found = next(canonical, word["word"])
    return italian_spelling(found) if language is Language.ITALIAN else found


def _grammar(word: Json, labels: Language) -> str:
    forms = word.get("forms", [])
    tags = {t for s in _senses(word)[:1] for t in s.get("tags", [])}
    for form in forms:
        if "canonical" in form.get("tags", []):
            tags |= set(form["tags"])
    notes = [label(labels, t) for t in _GRAMMAR if t in tags]
    for aspect in ("perfective", "imperfective"):
        partners = [f["form"] for f in forms if f.get("tags") == [aspect] and "source" not in f]
        if partners:
            notes.append(f"{label(labels, aspect)}: {', '.join(partners)}")
    return ", ".join(notes)


def _pronunciation(words: list[Json], language: Language) -> str:
    sounds = [s for w in words for s in w.get("sounds", []) if s.get("ipa")]
    sounds = [s for s in sounds if not _OLD & set(s.get("tags", []))]
    if language is Language.PORTUGUESE:
        sounds.sort(key=lambda s: "Brazil" not in s.get("tags", []))
    return sounds[0]["ipa"] if sounds else ""


def _sense(sense: Json) -> Sense:
    *parents, gloss = sense["glosses"]
    # "to have (done something); See Category:Italian transitive verbs" is for its editors.
    gloss = re.sub(r"[;,.]?\s*See (also )?Category:.*", "", gloss) or gloss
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
        # Some editions leave notes among the synonyms: "gw. (Śląsk) dóm".
        if s.get("word")
        and not _OLD & set(s.get("tags", []))
        and re.fullmatch(r"[^()?.]+", s["word"])
    ]
    return list(dict.fromkeys(found))[:8]
