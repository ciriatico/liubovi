from dataclasses import replace

import pytest

from liubovi.domain.errors import InvalidInput, NotFound, ProviderFailed
from liubovi.domain.exercise import ExerciseKind
from liubovi.domain.language import Language
from liubovi.domain.profile import Definitions


async def test_an_entry_is_translated_once(russian, model):
    first = await russian.dictionary.look_up("  Идти ", Language.RUSSIAN)
    assert await russian.dictionary.look_up("идти", Language.RUSSIAN) == first
    assert len(model.prompts) == 1
    assert first.translated_by == "local/fake-1"
    verb = first.parts_of_speech[0]
    assert verb.senses[0].definition == "pt 1"
    # The model has no say in the forms.
    assert dict(verb.inflections[0].rows)["ты"] == "идёшь"
    assert await russian.dictionary.recent(Language.RUSSIAN) == [first]


async def test_without_a_model_the_entry_stays_in_english(russian, model):
    model.failing = True
    entry = await russian.dictionary.look_up("идти", Language.RUSSIAN)
    assert (entry.translated_by, entry.parts_of_speech[0].senses[0].definition) == ("", "to go")
    model.failing = False
    entry = await russian.dictionary.look_up("идти", Language.RUSSIAN)
    assert entry.translated_by


async def test_malformed_translations_are_refused(russian, model):
    model.json = {"1": "ir"}
    entry = await russian.dictionary.look_up("идти", Language.RUSSIAN)
    assert not entry.translated_by


async def test_definitions_can_stay_in_the_language_of_the_word(russian, model):
    translated = await russian.dictionary.look_up("идти", Language.RUSSIAN)
    profile = await russian.community.profile()
    await russian.community.save_profile(replace(profile, definitions=Definitions.WORD))
    model.prompts.clear()
    entry = await russian.dictionary.look_up("идти", Language.RUSSIAN)
    assert entry.parts_of_speech[0].senses[0].definition.startswith("двигаться")
    assert not model.prompts
    # One chip for the word, not one for each language it was explained in.
    assert await russian.dictionary.recent(Language.RUSSIAN) == [entry]
    # The Russian edition, here, does not have this one.
    assert (await russian.dictionary.look_up("дома", Language.RUSSIAN)).explained_in == "pt-BR"
    await russian.community.save_profile(profile)
    assert await russian.dictionary.look_up("идти", Language.RUSSIAN) == translated


async def test_words_of_the_base_language_are_never_translated(russian, model):
    entry = await russian.dictionary.look_up("fazer", Language.PORTUGUESE)
    assert entry.parts_of_speech[0].senses[0].definition == "dar existência ou forma a"
    assert not model.prompts


async def test_unknown_words(russian, model):
    with pytest.raises(NotFound):
        await russian.dictionary.look_up("asdf", Language.RUSSIAN)
    assert not model.prompts


async def test_exercise_from_proposal_to_correction(russian, model):
    colleague, _, teacher = await russian.community.agents()
    model.json = {"title": "t", "instructions": "i", "content": "c"}
    with pytest.raises(InvalidInput):
        await russian.tutoring.propose(colleague.id, ExerciseKind.WRITING)
    exercise = await russian.tutoring.propose(teacher.id, ExerciseKind.WRITING)

    model.failing = True
    with pytest.raises(ProviderFailed):
        await russian.tutoring.submit(exercise.id, "мой ответ")
    [saved] = await russian.tutoring.all()
    assert (saved.answer, saved.correction) == ("мой ответ", None)

    model.failing = False
    model.json = {
        "score": 80,
        "corrected_text": "Мой ответ.",
        "feedback": "ok",
        "mistakes": [{"excerpt": "мой", "correction": "Мой", "explanation": "capital"}],
    }
    await russian.tutoring.submit(exercise.id, "мой ответ")
    [saved] = await russian.tutoring.all()
    assert saved.correction.mistakes[0].correction == "Мой"
    with pytest.raises(InvalidInput):
        await russian.tutoring.submit(exercise.id, "de novo")
