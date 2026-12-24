"""Real extracts (tests/fixtures, from Wiktionary, CC BY-SA) turned into entries."""

from liubovi.domain.language import BaseLanguage, Language
from tests.fakes import wiktionary


async def look_up(word, language, base=BaseLanguage.ENGLISH):
    entry = await wiktionary().find(word, language, base)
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
    entry, tables = await look_up("идти", Language.RUSSIAN, BaseLanguage.PORTUGUESE)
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
    entry, tables = await look_up("fazer", Language.PORTUGUESE, BaseLanguage.PORTUGUESE)
    assert tables["subjuntivo futuro"]["nós"] == "fizermos"
    assert tables["infinitivo pessoal"]["nós"] == "fazermos"
    assert tables["pretérito perfeito"]["você, ele, ela"] == "fez"
    assert entry.source_url == "https://en.wiktionary.org/wiki/fazer#Portuguese"


async def test_missing_words():
    assert await wiktionary().find("xyz", Language.FRENCH, BaseLanguage.ENGLISH) is None
