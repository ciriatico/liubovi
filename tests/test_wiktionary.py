"""Real extracts (tests/fixtures, from Wiktionary, CC BY-SA) turned into entries."""

from liubovi.domain.language import Language
from liubovi.domain.lexicon import normalize_query
from liubovi.infrastructure.wiktionary.kaikki import _sense
from tests.fakes import wiktionary


async def look_up(word, language, labels=Language.ENGLISH):
    entry = await wiktionary().find(word, language, labels)
    first = entry.parts_of_speech[0]
    return entry, {t.title: dict(t.rows) for t in first.inflections}


async def test_an_inflected_form_leads_to_its_lemma():
    entry, tables = await look_up("idę", Language.POLISH)
    assert (entry.query, entry.headword) == ("idę", "iść")
    assert entry.parts_of_speech[0].grammar == "imperfective, perfective: pójść"
    assert list(tables)[0] == "present"


async def test_polish_persons_are_recovered_from_the_endings():
    _, tables = await look_up("iść", Language.POLISH)
    assert tables["present"] == {
        "ja": "idę",
        "ty": "idziesz",
        "on, ona, ono": "idzie",
        "impersonal": "idzie się",
        "my": "idziemy",
        "wy": "idziecie",
        "oni, one": "idą",
    }
    past = tables["past"]
    assert (past["ja (masculine)"], past["ty (feminine)"], past["ona"]) == (
        "szedłem",
        "szłaś",
        "szła",
    )
    assert tables["future"]["wy"] == "będziecie iść"
    assert tables["imperative"]["ty"] == "idź"


async def test_polish_adjectives():
    _, tables = await look_up("dobry", Language.POLISH)
    assert tables["masculine"]["nominative"] == "dobry"
    assert tables["feminine"]["accusative"] == "dobrą"
    assert tables["plural (masculine personal)"]["nominative"] == "dobrzy"
    assert tables["plural (other)"]["nominative"] == "dobre"
    assert tables["forms"] == {"comparative": "lepszy", "superlative": "najlepszy"}


async def test_russian_has_stress_and_no_old_spelling():
    entry, tables = await look_up("идти", Language.RUSSIAN, Language.PORTUGUESE)
    assert entry.headword == "идти́"
    assert tables["presente"]["ты"] == "идёшь"
    assert tables["passado"] == {
        "masculino": "шёл",
        "feminino": "шла́",
        "neutro": "шло́",
        "plural": "шли́",
    }
    forms = " ".join(form for table in tables.values() for form in table.values())
    assert "ъ" not in forms


async def test_a_word_that_is_also_a_form_of_another():
    entry, _ = await look_up("дома", Language.RUSSIAN)
    assert entry.parts_of_speech[0].senses[0].definition == "at home"
    assert entry.see_also == ["дом"]


async def test_portuguese_moods_have_their_own_tables():
    entry, tables = await look_up("fazer", Language.PORTUGUESE, Language.PORTUGUESE)
    assert tables["subjuntivo futuro"]["nós"] == "fizermos"
    assert tables["infinitivo pessoal"]["nós"] == "fazermos"
    assert tables["pretérito perfeito"]["você, ele, ela"] == "fez"
    assert entry.source_url == "https://en.wiktionary.org/wiki/fazer#Portuguese"


async def test_missing_words():
    assert await wiktionary().find("xyz", Language.FRENCH, Language.ENGLISH) is None


async def test_italian_is_spelled_without_the_stress_marks_of_wiktionary():
    entry, tables = await look_up("andare", Language.ITALIAN)
    assert entry.headword == "andare"
    assert tables["present"]["io"] == "vado"  # Not "vàdo", nor the archaic "vo".
    assert tables["future"]["lui, lei"] == "andrà"
    assert tables["imperative"]["Lei"] == "vada"
    assert tables["negative imperative"]["tu"] == "non andare"
    assert tables["historic past"]["lui, lei"] == "andò"
    _, tables = await look_up("bello", Language.ITALIAN)
    assert tables["forms"]["masculine plural"] == "belli, bei, begli"


async def test_a_common_form_wins_over_a_rare_word_spelled_like_it():
    entry, _ = await look_up("vado", Language.ITALIAN)
    assert (entry.headword, entry.see_also) == ("andare", ["guado"])


async def test_definitions_in_the_language_of_the_word():
    entry = await wiktionary().find_native("vado", Language.ITALIAN)
    verb = entry.parts_of_speech[0]
    assert (entry.explained_in, entry.headword, verb.name) == ("it", "andare", "verbo")
    assert verb.senses[0].definition == "muoversi da un luogo verso un altro luogo"
    assert verb.inflections[0].title == "presente"
    assert entry.source_url == "https://it.wiktionary.org/wiki/andare#Italiano"


async def test_each_homonym_keeps_its_own_forms():
    entry = await wiktionary().find_native("жать", Language.RUSSIAN)
    press, reap = entry.parts_of_speech
    assert press.senses[0].definition == "давить, стискивать, сжимать"
    assert dict(press.inflections[0].rows)["я"] == "жму́"
    assert "убирать урожай" in reap.senses[0].definition
    assert dict(reap.inflections[0].rows)["я"] == "жну́"


async def test_words_missing_from_their_own_edition():
    assert await wiktionary().find_native("дома", Language.RUSSIAN) is None


def test_notes_for_the_editors_of_wiktionary_are_left_out():
    gloss = "to have (done something); See Category:Italian transitive verbs and Category:Others."
    assert _sense({"glosses": [gloss]}).definition == "to have (done something)"


async def test_a_form_without_a_page_leads_to_its_base_word():
    entry = await wiktionary().find("idącymi", Language.POLISH, Language.ENGLISH)
    assert (entry.query, entry.headword) == ("idącymi", "iść")


async def test_expressions_in_either_edition():
    # The French edition spells it with another apostrophe.
    for find in (
        wiktionary().find("coup d'envoi", Language.FRENCH, Language.ENGLISH),
        wiktionary().find_native("coup d'envoi", Language.FRENCH),
    ):
        entry = await find
        assert entry.headword == "coup d'envoi"
        assert entry.parts_of_speech[0].senses


async def test_an_inflected_expression_leads_to_its_base():
    entry = await wiktionary().find("coups d'envoi", Language.FRENCH, Language.ENGLISH)
    assert entry.headword == "coup d'envoi"


async def test_an_article_stuck_to_the_word_is_left_out():
    entry = await wiktionary().find("l'andare", Language.ITALIAN, Language.ENGLISH)
    assert entry.headword == "andare"


def test_both_apostrophes_are_the_same_query():
    assert normalize_query("Coup  d’envoi") == "coup d'envoi"
