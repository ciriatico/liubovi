"""Wiktionary's grammatical tags, written for the learner."""

from liubovi.domain.language import Language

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
    "before-noun": ("before a noun", "antes de substantivo"),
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

# For definitions in the word's own language: only the tags that each language uses.
_OWN_LABELS = {
    Language.RUSSIAN: {
        "noun": "существительное", "name": "имя собственное", "verb": "глагол",
        "adj": "прилагательное", "adv": "наречие", "pron": "местоимение", "prep": "предлог",
        "conj": "союз", "intj": "междометие", "num": "числительное", "det": "определитель",
        "particle": "частица", "phrase": "выражение", "prep_phrase": "предложное сочетание",
        "proverb": "пословица", "prefix": "приставка", "suffix": "суффикс", "character": "буква",
        "masculine": "мужской род", "feminine": "женский род", "neuter": "средний род",
        "singular": "ед. число", "plural": "мн. число",
        "animate": "одушевлённое", "inanimate": "неодушевлённое", "person": "лицо",
        "imperfective": "несовершенный вид", "perfective": "совершенный вид",
        "comparative": "сравнительная степень", "superlative": "превосходная степень",
        "short-form": "краткая форма",
        "nominative": "именительный", "genitive": "родительный", "partitive": "разделительный",
        "dative": "дательный", "accusative": "винительный", "instrumental": "творительный",
        "prepositional": "предложный", "locative": "местный", "vocative": "звательный",
        "present": "настоящее", "past": "прошедшее", "future": "будущее",
        "conditional": "условное", "imperative": "повелительное", "infinitive": "инфинитив",
        "participle": "причастие", "adverbial": "обстоятельственное",
        "active": "действительное", "passive": "страдательное", "impersonal": "безличное",
        "noun-from-verb": "отглагольное существительное",
        "non-finite": "неличные формы", "forms": "формы", "any": "все лица",
    },
    Language.POLISH: {
        "noun": "rzeczownik", "name": "nazwa własna", "verb": "czasownik", "adj": "przymiotnik",
        "adv": "przysłówek", "pron": "zaimek", "prep": "przyimek", "conj": "spójnik",
        "intj": "wykrzyknik", "num": "liczebnik", "det": "określnik", "particle": "partykuła",
        "phrase": "wyrażenie", "prep_phrase": "wyrażenie przyimkowe", "proverb": "przysłowie",
        "prefix": "przedrostek", "suffix": "przyrostek", "contraction": "forma ściągnięta",
        "character": "litera",
        "masculine": "rodzaj męski", "feminine": "rodzaj żeński", "neuter": "rodzaj nijaki",
        "singular": "l. poj.", "plural": "l. mn.",
        "virile": "męskoosobowy", "nonvirile": "niemęskoosobowy",
        "animate": "żywotny", "inanimate": "nieżywotny",
        "animal-not-person": "zwierzęcy", "person": "osobowy",
        "imperfective": "niedokonany", "perfective": "dokonany",
        "comparative": "stopień wyższy", "superlative": "stopień najwyższy",
        "nominative": "mianownik", "genitive": "dopełniacz", "dative": "celownik",
        "accusative": "biernik", "instrumental": "narzędnik", "locative": "miejscownik",
        "vocative": "wołacz",
        "present": "teraźniejszy", "past": "przeszły", "future": "przyszły",
        "conditional": "tryb przypuszczający", "imperative": "tryb rozkazujący",
        "infinitive": "bezokolicznik", "participle": "imiesłów", "adverbial": "przysłówkowy",
        "active": "czynny", "passive": "bierny", "anterior": "uprzedni",
        "contemporary": "współczesny", "noun-from-verb": "rzeczownik odczasownikowy",
        "impersonal": "bezosobowo", "non-finite": "formy nieosobowe", "forms": "formy",
        "any": "wszystkie osoby",
    },
    Language.FRENCH: {
        "noun": "nom", "name": "nom propre", "verb": "verbe", "adj": "adjectif", "adv": "adverbe",
        "pron": "pronom", "prep": "préposition", "conj": "conjonction", "intj": "interjection",
        "num": "numéral", "det": "déterminant", "article": "article", "particle": "particule",
        "phrase": "expression", "prep_phrase": "locution prépositive", "proverb": "proverbe",
        "prefix": "préfixe", "suffix": "suffixe", "contraction": "contraction",
        "character": "lettre",
        "masculine": "masculin", "feminine": "féminin", "singular": "singulier",
        "plural": "pluriel", "comparative": "comparatif", "superlative": "superlatif",
        "before-vowel": "devant une voyelle",
        "present": "présent", "past": "passé", "future": "futur", "imperfect": "imparfait",
        "historic": "simple", "pluperfect": "plus-que-parfait",
        "conditional": "conditionnel", "subjunctive": "subjonctif", "imperative": "impératif",
        "infinitive": "infinitif", "gerund": "gérondif", "participle": "participe",
        "impersonal": "impersonnel", "non-finite": "formes non personnelles",
        "forms": "formes", "any": "toutes les personnes",
    },
    Language.ITALIAN: {
        "noun": "sostantivo", "name": "nome proprio", "verb": "verbo", "adj": "aggettivo",
        "adv": "avverbio", "pron": "pronome", "prep": "preposizione", "conj": "congiunzione",
        "intj": "interiezione", "num": "numerale", "det": "determinante", "article": "articolo",
        "particle": "particella", "phrase": "espressione", "prep_phrase": "locuzione",
        "proverb": "proverbio", "prefix": "prefisso", "suffix": "suffisso",
        "contraction": "preposizione articolata", "character": "lettera",
        "masculine": "maschile", "feminine": "femminile", "singular": "singolare",
        "plural": "plurale", "comparative": "comparativo", "superlative": "superlativo",
        "present": "presente", "past": "passato", "future": "futuro", "imperfect": "imperfetto",
        "historic": "remoto", "conditional": "condizionale", "subjunctive": "congiuntivo",
        "imperative": "imperativo", "negative": "negativo", "infinitive": "infinito",
        "gerund": "gerundio", "participle": "participio", "impersonal": "impersonale",
        "non-finite": "forme indefinite", "forms": "forme", "any": "tutte le persone",
    },
    Language.SPANISH: {
        "noun": "sustantivo", "name": "nombre propio", "verb": "verbo", "adj": "adjetivo",
        "adv": "adverbio", "pron": "pronombre", "prep": "preposición", "conj": "conjunción",
        "intj": "interjección", "num": "numeral", "det": "determinante", "article": "artículo",
        "particle": "partícula", "phrase": "expresión", "prep_phrase": "locución preposicional",
        "proverb": "refrán", "prefix": "prefijo", "suffix": "sufijo",
        "contraction": "contracción", "character": "letra",
        "masculine": "masculino", "feminine": "femenino", "neuter": "neutro",
        "singular": "singular", "plural": "plural", "comparative": "comparativo",
        "superlative": "superlativo", "before-noun": "ante sustantivo",
        "present": "presente", "past": "pasado", "future": "futuro", "imperfect": "imperfecto",
        "preterite": "pretérito", "conditional": "condicional", "subjunctive": "subjuntivo",
        "imperative": "imperativo", "negative": "negativo", "infinitive": "infinitivo",
        "gerund": "gerundio", "participle": "participio", "impersonal": "impersonal",
        "non-finite": "formas no personales", "forms": "formas", "any": "todas las personas",
    },
}  # fmt: skip

_PRONOUNS = {
    Language.RUSSIAN: ("я", "ты", "он, она, оно", "мы", "вы", "они"),
    Language.POLISH: ("ja", "ty", "on, ona, ono", "my", "wy", "oni, one"),
    Language.FRENCH: ("je", "tu", "il, elle, on", "nous", "vous", "ils, elles"),
    Language.ITALIAN: ("io", "tu", "lui, lei", "noi", "voi", "loro"),
    Language.SPANISH: (
        "yo",
        "tú",
        "él, ella, usted",
        "nosotros",
        "vosotros",
        "ellos, ellas, ustedes",
    ),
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


def label(explained_in: Language, *tags: str) -> str:
    words = [_word(explained_in, t) for t in tags]
    # Adjectives go before the noun in English, after it in the other languages.
    return " ".join(reversed(words) if explained_in is Language.ENGLISH else words)


def _word(explained_in: Language, tag: str) -> str:
    if own := _OWN_LABELS.get(explained_in):
        return own.get(tag) or _word(Language.ENGLISH, tag)
    english, portuguese = _LABELS.get(tag, (tag.replace("-", " "),) * 2)
    return portuguese if explained_in is Language.PORTUGUESE else english


def pronoun(language: Language, person: int, plural: bool, gender: str | None) -> str:
    """`person` is 1, 2 or 3."""
    by_gender = _THIRD_BY_GENDER.get(language, {})
    if person == 3 and gender in by_gender:
        return by_gender[gender]
    return _PRONOUNS[language][person - 1 + 3 * plural]
