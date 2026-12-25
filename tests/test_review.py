import pytest

from liubovi.domain.errors import NotFound
from liubovi.domain.exercise import Mistake
from liubovi.domain.language import Language
from liubovi.domain.profile import ModelRef
from liubovi.domain.review import Piece, mark_mistakes
from tests.test_chat import direct

TEXT = "есть ли билеты на поезде?"
ANSWER = {
    "corrected_text": "есть ли билеты на поезд?",
    "mistakes": [{"excerpt": "на поезде", "correction": "на поезд", "explanation": "accusative"}],
}


def mark(text, *mistakes):
    return mark_mistakes(text, [Mistake(e, c, "") for e, c in mistakes])


def test_the_pieces_add_up_to_the_message():
    pieces = mark(TEXT, ("поезде", "поезд"), ("Есть", "Будут"))
    assert "".join(p.text for p in pieces) == TEXT
    assert [p.correction for p in pieces] == ["Будут", None, "поезд", None]


@pytest.mark.parametrize(
    "mistake",
    [("вокзале", "вокзал"), ("поезд", "поезда"), ("на", "на"), ("", "x"), ("поезде", " Поезде, ")],
)
def test_mistakes_that_are_not_in_the_text_are_left_out(mistake):
    assert mark(TEXT, mistake) == [Piece(TEXT)]


def test_repeated_and_overlapping_mistakes():
    assert [p.correction for p in mark("я я", ("я", "a"), ("я", "b"))] == ["a", None, "b"]
    assert len(mark(TEXT, ("на поезде", "на поезд"), ("поезде", "поезда"))) == 3


@pytest.mark.parametrize(
    ("text", "mistakes", "corrected"),
    [
        ("avec mon sœur, hier", [("mon sœur", "ma")], "avec ma sœur, hier"),
        ("z mój brat.", [("mój", "moim"), ("brat", "bratem")], "z moim bratem."),
        ("z mój brat.", [("mój brat", "moim bratem")], "z moim bratem."),
        ("I have seen him ago", [("ago", "before")], "I saw him before"),
        ("идти в школа", [("школа", "школу")], ""),
    ],
)
def test_the_corrected_text_settles_half_given_corrections(text, mistakes, corrected):
    pieces = mark_mistakes(text, [Mistake(e, c, "") for e, c in mistakes], corrected)
    joined = "".join(p.text if p.correction is None else p.correction for p in pieces)
    expected = {"I saw him before": "I have seen him before", "": "идти в школу"}
    assert joined == expected.get(corrected, corrected)


async def test_messages_are_checked_once(russian, model):
    chat = await direct(russian)
    model.json = ANSWER
    sent = await russian.chat.send_text(chat.id, TEXT)
    with russian.events.subscribe() as queue:
        await russian.review.review_new(chat.id)
        await russian.review.review_new(chat.id)
        assert [queue.get_nowait().type for _ in range(queue.qsize())] == ["review"]
    assert len(model.prompts) == 1
    [item] = await russian.review.to_go_over()
    assert (item.message, item.review.pieces[1]) == (
        sent,
        Piece("на поезде", "на поезд", "accusative"),
    )
    await russian.review.dismiss(sent.id)
    assert await russian.review.to_go_over() == []
    assert (await russian.review.of_conversation(chat.id))[0].dismissed


async def test_right_messages_have_nothing_to_go_over(russian, model):
    chat = await direct(russian)
    model.json = {"corrected_text": TEXT, "mistakes": []}
    await russian.chat.send_text(chat.id, TEXT)
    await russian.review.review_new(chat.id)
    assert await russian.review.to_go_over() == []
    assert len(await russian.review.of_conversation(chat.id)) == 1


async def test_a_failed_check_is_tried_again_with_the_next_message(russian, model):
    chat = await direct(russian)
    model.json, model.failing = ANSWER, True
    await russian.chat.send_text(chat.id, TEXT)
    await russian.review.review_new(chat.id)
    model.failing = False
    await russian.chat.send_text(chat.id, TEXT)
    await russian.review.review_new(chat.id)
    assert len(await russian.review.to_go_over()) == 2


async def test_corrections_have_their_own_model_and_can_be_off(russian, model):
    profile = await russian.community.profile()
    profile.correction_model = ModelRef("local", "careful")
    await russian.community.save_profile(profile)
    chat = await direct(russian)
    model.json = ANSWER
    await russian.chat.send_text(chat.id, TEXT)
    await russian.review.review_new(chat.id)
    assert model.models == ["careful"]
    profile.corrections_enabled = False
    await russian.community.save_profile(profile)
    await russian.chat.send_text(chat.id, TEXT)
    await russian.review.review_new(chat.id)
    assert model.models == ["careful"]


async def test_opened_words_come_back_in_an_opener(russian, model, clock):
    chat = await direct(russian)
    sent = await russian.chat.send_text(chat.id, "куда идёшь")
    await russian.dictionary.open_in_message(sent.id, "идти", Language.RUSSIAN)
    await russian.dictionary.open_in_message(sent.id, "идти", Language.RUSSIAN)
    [word] = await russian.review.opened_words()
    assert (word.form, word.gloss, word.message) == ("идти", "pt 1", sent)
    await russian.chat.reply(chat.id)
    clock.advance(days=2)
    await russian.chat.take_initiatives()
    assert any("идти́ (pt 1)" in p.turns[-1].text for p in model.prompts)
    await russian.review.forget_word(Language.RUSSIAN, word.headword)
    assert await russian.review.opened_words() == []


async def test_a_word_outlives_its_conversation(russian, model):
    a, b, _ = await russian.community.agents()
    group = await russian.community.create_group("", [a.id, b.id], banter=0)
    sent = await russian.chat.send_text(group.id, "куда идёшь")
    await russian.dictionary.open_in_message(sent.id, "идти", Language.RUSSIAN)
    await russian.community.remove_group(group.id)
    assert (await russian.review.opened_words())[0].message is None
    with pytest.raises(NotFound):
        await russian.dictionary.open_in_message(sent.id, "идти", Language.RUSSIAN)
