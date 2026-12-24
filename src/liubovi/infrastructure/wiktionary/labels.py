"""Wiktionary's grammatical tags, written for the learner."""

from liubovi.domain.language import BaseLanguage, Language

# tag: (English, Portuguese)
_LABELS = {
    # Word classes
    "noun": ("noun", "substantivo"),
    "name": ("proper noun", "nome próprio"),
    "verb": ("verb", "verbo"),
    "adj": ("adjective", "adjetivo"),
    "adv": ("adverb", "advérbio"),
    "pron": ("pronoun", "pronome"),
    "prep": ("preposition", "preposição"),
    "conj": ("conjunction", "conjunção"),
    "intj": ("interjection", "interjeição"),
    "num": ("numeral", "numeral"),
    "det": ("determiner", "determinante"),
    "article": ("article", "artigo"),
    "particle": ("particle", "partícula"),
    "phrase": ("phrase", "expressão"),
    "prep_phrase": ("prepositional phrase", "locução prepositiva"),
    "proverb": ("proverb", "provérbio"),
    "prefix": ("prefix", "prefixo"),
    "suffix": ("suffix", "sufixo"),
    "contraction": ("contraction", "contração"),
    "character": ("letter", "letra"),
    # Gender, number, animacy, aspect
    "masculine": ("masculine", "masculino"),
    "feminine": ("feminine", "feminino"),
    "neuter": ("neuter", "neutro"),
    "singular": ("singular", "singular"),
    "plural": ("plural", "plural"),
    "virile": ("masculine personal", "masculino pessoal"),
    "nonvirile": ("other", "demais"),
    "animate": ("animate", "animado"),
    "inanimate": ("inanimate", "inanimado"),
    "animal-not-person": ("animal", "animal"),
    "person": ("person", "pessoa"),
    "imperfective": ("imperfective", "imperfectivo"),
    "perfective": ("perfective", "perfectivo"),
    "comparative": ("comparative", "comparativo"),
    "superlative": ("superlative", "superlativo"),
    "short-form": ("short form", "forma curta"),
    "before-vowel": ("before a vowel", "antes de vogal"),
    # Cases
    "nominative": ("nominative", "nominativo"),
    "genitive": ("genitive", "genitivo"),
    "partitive": ("partitive", "partitivo"),
    "dative": ("dative", "dativo"),
    "accusative": ("accusative", "acusativo"),
    "instrumental": ("instrumental", "instrumental"),
    "locative": ("locative", "locativo"),
    "prepositional": ("prepositional", "prepositivo"),
    "vocative": ("vocative", "vocativo"),
    # Moods, tenses and verbal nouns
    "present": ("present", "presente"),
    "past": ("past", "passado"),
    "future": ("future", "futuro"),
    "imperfect": ("imperfect", "imperfeito"),
    "preterite": ("preterite", "pretérito perfeito"),
    "pluperfect": ("pluperfect", "mais-que-perfeito"),
    "historic": ("historic", "simples"),
    "conditional": ("conditional", "condicional"),
    "subjunctive": ("subjunctive", "subjuntivo"),
    "imperative": ("imperative", "imperativo"),
    "negative": ("negative", "negativo"),
    "infinitive": ("infinitive", "infinitivo"),
    "personal-infinitive": ("personal infinitive", "infinitivo pessoal"),
    "gerund": ("gerund", "gerúndio"),
    "participle": ("participle", "particípio"),
    "adverbial": ("adverbial", "adverbial"),
    "active": ("active", "ativo"),
    "passive": ("passive", "passivo"),
    "anterior": ("anterior", "anterior"),
    "contemporary": ("contemporary", "simultâneo"),
    "noun-from-verb": ("verbal noun", "substantivo verbal"),
    "impersonal": ("impersonal", "impessoal"),
    # Ours
    "non-finite": ("non-finite forms", "formas nominais"),
    "forms": ("forms", "formas"),
    "any": ("all persons", "todas as pessoas"),
}

_PRONOUNS = {
    Language.RUSSIAN: ("я", "ты", "он, она, оно", "мы", "вы", "они"),
    Language.POLISH: ("ja", "ty", "on, ona, ono", "my", "wy", "oni, one"),
    Language.FRENCH: ("je", "tu", "il, elle, on", "nous", "vous", "ils, elles"),
    Language.PORTUGUESE: ("eu", "tu", "você, ele, ela", "nós", "vós", "vocês, eles, elas"),
    Language.ENGLISH: ("I", "you", "he, she, it", "we", "you", "they"),
}
_THIRD_BY_GENDER = {
    Language.POLISH: {
        "masculine": "on",
        "feminine": "ona",
        "neuter": "ono",
        "virile": "oni",
        "nonvirile": "one",
    },
}


def label(base: BaseLanguage, *tags: str) -> str:
    column = 0 if base is BaseLanguage.ENGLISH else 1
    words = [_LABELS[t][column] if t in _LABELS else t.replace("-", " ") for t in tags]
    # Adjectives go before the noun in English, after it in Portuguese.
    return " ".join(words if column else reversed(words))


def pronoun(language: Language, person: int, plural: bool, gender: str | None) -> str:
    """`person` is 1, 2 or 3."""
    by_gender = _THIRD_BY_GENDER.get(language, {})
    if person == 3 and gender in by_gender:
        return by_gender[gender]
    return _PRONOUNS[language][person - 1 + 3 * plural]
