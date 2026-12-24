"""Turns Wiktionary's flat list of tagged forms into tables."""

import re
from collections.abc import Iterable
from typing import Any

from liubovi.domain.language import BaseLanguage, Language
from liubovi.domain.lexicon import InflectionTable
from liubovi.infrastructure.wiktionary.labels import label, pronoun

Tags = frozenset[str]
Form = tuple[str, Tags, bool]  # text, tags, whether it comes from an inflection table

_IGNORED = {
    "table-tags", "inflection-template", "class", "romanization", "canonical",
    "archaic", "obsolete", "dated", "nonstandard", "alternative", "dialectal", "rare",
    "humorous", "multiword-construction", "misspelling",
}  # fmt: skip
_CASES = (
    "nominative", "genitive", "partitive", "dative", "accusative",
    "instrumental", "prepositional", "locative", "vocative",
)  # fmt: skip
_GENDERS = ("masculine", "feminine", "neuter", "virile", "nonvirile")
_PERSONS = {"first-person": 1, "second-person": 2, "third-person": 3}
_NON_FINITE = ("infinitive", "gerund", "participle", "noun-from-verb")
# Order of the tables, most useful first. The noun comes first, then what qualifies it.
_TENSES = [
    ("present",), ("past",), ("preterite",), ("imperfect",), ("future",),
    ("conditional",), ("imperative",), ("imperative", "negative"),
    ("subjunctive", "present"), ("subjunctive", "imperfect"), ("subjunctive", "past"),
    ("subjunctive", "future"), ("personal-infinitive",),
    ("past", "historic"), ("pluperfect",),
]  # fmt: skip


def tables(
    raw: Iterable[dict[str, Any]], word: str, pos: str, language: Language, base: BaseLanguage
) -> list[InflectionTable]:
    forms = list(_usable(raw, word, language))
    if pos == "verb":
        return _verb([f for f in forms if f[2]] or forms, language, base)
    if pos == "pron":
        forms = _of_this_pronoun(forms, word)
    return _nominal(forms, language, base)


def _usable(raw: Iterable[dict[str, Any]], word: str, language: Language) -> Iterable[Form]:
    for item in raw:
        text, tags = item.get("form", ""), frozenset(item.get("tags", []))
        # "-(e)m szedł" and the like are movable endings, not forms to learn.
        if not text or text.startswith("-") or tags & _IGNORED:
            continue
        if language is Language.RUSSIAN and (
            not re.search("[а-яё]", text, re.IGNORECASE) or re.search("[ѣіѳ]|ъ$", text)
        ):
            continue  # Transliterations and pre-1918 spellings that were not tagged as such.
        if language is Language.ENGLISH and text.startswith("'"):
            continue  # "'re"
        if (
            language is Language.FRENCH
            and re.search("[ '’-]", text)
            and not re.match("se |s['’]", word)
        ):
            continue  # "me suis", "m'en suis": the pronominal verb, in the page of the plain one.
        yield text.rstrip("*^"), tags, "source" in item


def _of_this_pronoun(forms: list[Form], word: str) -> list[Form]:
    """Russian pages of pronouns decline all of them: keep the one that was looked up."""
    marks = {*_PERSONS, "singular", "plural", *_GENDERS, "reflexive"}
    for text, tags, _ in forms:
        if "nominative" in tags and text.replace("\u0301", "") == word:
            own = [f for f in forms if f[1] & marks == tags & marks]
            # "я" and "мы" cannot be told apart: better no table than a wrong one.
            return own if len({f[0] for f in own if "nominative" in f[1]}) == 1 else []
    return []


class _Tables:
    """Collects rows, joining alternative forms that share a label."""

    def __init__(self) -> None:
        self._tables: dict[Any, dict[str, list[str]]] = {}

    def add(self, table: Any, row: str, text: str) -> None:
        forms = self._tables.setdefault(table, {}).setdefault(row, [])
        if text not in forms:
            forms.append(text)

    def get(self, table: Any, title: str) -> list[InflectionTable]:
        rows = self._tables.pop(table, {})
        return [InflectionTable(title, [(k, ", ".join(v)) for k, v in rows.items()])] * bool(rows)


# --- Verbs ---


def _verb(forms: list[Form], language: Language, base: BaseLanguage) -> list[InflectionTable]:
    found = _Tables()
    for text, tags, _ in sorted(forms, key=lambda f: _person_order(f, language)):
        person = _person(text, tags, language)
        kind = next((k for k in _NON_FINITE if k in tags), None)
        if kind and not (kind == "infinitive" and person):
            if not tags & {"feminine", "neuter", "plural"}:
                details = (
                    "adverbial",
                    "active",
                    "passive",
                    "present",
                    "past",
                    "anterior",
                    "contemporary",
                )
                extra = (
                    [] if kind in ("infinitive", "gerund") else [d for d in details if d in tags]
                )
                found.add("non-finite", label(base, kind, *extra), text)
            continue
        tense = ("personal-infinitive",) if kind else _tense(tags)
        if tense is None or (language is Language.ENGLISH and "subjunctive" in tags):
            continue
        if language is Language.POLISH and tense == ("conditional",) and re.match(r"by\w* ", text):
            continue  # "bym szedł", a variant of "szedłbym".
        if language is Language.POLISH and text.startswith("będ"):
            # Offered with the infinitive and with the past form: the first is enough.
            if not text.endswith(("ć", "c", "się")):
                continue
            tags -= set(_GENDERS)
        found.add(tense, _subject(tags, person, language, base), text)
    result = []
    for tense in _TENSES:
        result += found.get(tense, label(base, *tense))
    return result + found.get("non-finite", label(base, "non-finite"))


def _tense(tags: Tags) -> tuple[str, ...] | None:
    if "conditional" in tags:
        return ("conditional",)
    if "imperative" in tags:
        return ("imperative", "negative") if "negative" in tags else ("imperative",)
    if "historic" in tags:
        return ("past", "historic")
    for tense in ("pluperfect", "imperfect", "preterite", "future", "present", "past"):
        if tense in tags:
            return ("subjunctive", tense) if "subjunctive" in tags else (tense,)
    return None


def _person(text: str, tags: Tags, language: Language) -> int | None:
    for tag, number in _PERSONS.items():
        if tag in tags:
            return number
    if language is not Language.POLISH or not tags & {"singular", "plural"}:
        return None
    if tags & set(_NON_FINITE) or "impersonal" in tags:
        return None
    # The extraction loses the 1st and 2nd persons of Polish, but the endings tell them apart.
    word = text.removesuffix(" się")
    word = word.split()[0] if word.startswith("będ") else word
    if "plural" in tags:
        return 2 if word.endswith("cie") else 1
    if "imperative" in tags:
        return 1 if word.startswith("niech ") else 2
    return 2 if word.endswith(("sz", "ś")) else 1


def _person_order(form: Form, language: Language) -> tuple[bool, int]:
    text, tags, _ = form
    return "plural" in tags, _person(text, tags, language) or 9


def _subject(tags: Tags, person: int | None, language: Language, base: BaseLanguage) -> str:
    plural = "plural" in tags
    gender = next((g for g in _GENDERS if g in tags), None)
    if person:
        who = pronoun(language, person, plural, gender)
        return f"{who} ({label(base, gender)})" if gender and person < 3 else who
    if "impersonal" in tags:
        return label(base, "impersonal")
    if plural:
        return (
            pronoun(language, 1, True, None) + ", you, they"
            if language is Language.ENGLISH
            else label(base, "plural")
        )
    return label(base, gender or ("singular" if "singular" in tags else "any"))


# --- Everything else ---


def _nominal(forms: list[Form], language: Language, base: BaseLanguage) -> list[InflectionTable]:
    found = _Tables()
    columns: list[tuple[str, ...]] = []
    declined = [f for f in forms if f[2] and _case(f[1], language)]
    for text, tags, _ in sorted(declined, key=lambda f: _CASES.index(_case(f[1], language) or "")):
        case = _case(tags, language) or ""
        animacy = [a for a in ("animate", "inanimate") if a in tags]
        row = label(base, case) + (f" ({label(base, animacy[0])})" if animacy else "")
        for column in _columns(tags, language):
            if column not in columns:
                columns.append(column)
            found.add(column, row, text)
    result = []
    order = [*_GENDERS[:3], "singular", "plural", "forms"]
    for column in sorted(columns, key=lambda c: (order.index(c[0]), len(c), c)):
        title = label(base, column[0])
        result += found.get(column, f"{title} ({label(base, column[1])})" if column[1:] else title)
    for text, tags, _ in forms:
        name = _short_label(text, tags, base)
        if name:
            found.add("forms", name, text)
    return result + found.get("forms", label(base, "forms"))


def _case(tags: Tags, language: Language) -> str | None:
    case = next((c for c in _CASES if c in tags), None)
    if not case and language is Language.POLISH and "error-unrecognized-form" in tags:
        return "nominative"  # Its label is "nominative, vocative", which the extraction misses.
    return case


def _columns(tags: Tags, language: Language) -> list[tuple[str, ...]]:
    if "plural" in tags:
        if "virile" in tags or "nonvirile" in tags:
            return [("plural", "virile" if "virile" in tags else "nonvirile")]
        # In Polish adjectives, the plural that is not masculine personal has no tag.
        return [("plural", "nonvirile")] if "error-unrecognized-form" in tags else [("plural",)]
    return [(g,) for g in _GENDERS[:3] if g in tags] or [
        ("singular",) if "singular" in tags else ("forms",)
    ]


def _short_label(text: str, tags: Tags, base: BaseLanguage) -> str | None:
    known = (
        "comparative",
        "superlative",
        "masculine",
        "feminine",
        "neuter",
        "plural",
        "before-vowel",
        "short-form",
    )
    unwanted = {"diminutive", "augmentative", "pejorative", "derived", "relational", "ironic"}
    chosen = [t for t in known if t in tags]
    if tags & (unwanted | set(_CASES) | {"error-unrecognized-form"}) or not chosen:
        return None
    if tags & {"comparative", "superlative"}:
        if " " in text or tags & {"feminine", "plural"}:
            return None
        return label(base, chosen[0])
    if chosen == ["masculine"]:
        return None
    # Read "feminine plural" as a pair of adjectives, with no noun to put first.
    return " ".join(label(base, t) for t in chosen)
