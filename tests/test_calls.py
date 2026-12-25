import pytest

from liubovi.application.calls import HISTORY_CHARACTERS
from liubovi.domain.errors import InvalidInput, ProviderUnavailable
from liubovi.domain.language import BaseLanguage, Language, Level


async def direct_chat(app):
    return next(c.conversation for c in await app.chat.all() if not c.conversation.is_group)


async def test_the_agent_picks_up_as_itself(russian, outside):
    chat = await direct_chat(russian)
    agent = next(a for a in await russian.community.agents() if a.id == chat.agent_ids[0])
    await russian.chat.send_text(chat.id, "я люблю чай")

    assert await russian.calls.start(chat.id, "offer") == "answer to offer"

    call = outside.voice_calls.started[0]
    system = call["prompt"].system
    assert agent.name in system and agent.personality in system
    assert "voice call" in system and "This is a chat" not in system
    assert "Delegation policy:" in system
    assert call["prompt"].turns[-1].text == "я люблю чай"
    assert "Russian" in call["greeting"]
    assert call["patient"]


async def test_instructions_of_the_learner_come_last(russian, outside):
    chat = await direct_chat(russian)
    agent = next(a for a in await russian.community.agents() if a.id == chat.agent_ids[0])
    agent.instructions = "Correct everything."
    await russian.community.update_agent(agent)
    await russian.calls.start(chat.id, "offer")
    assert outside.voice_calls.started[0]["prompt"].system.endswith("Correct everything.")


async def test_only_the_end_of_a_long_chat_goes_along(russian, outside):
    chat = await direct_chat(russian)
    for letter in "abc":
        await russian.chat.send_text(chat.id, letter * (HISTORY_CHARACTERS // 2))
    await russian.calls.start(chat.id, "offer")
    turns = outside.voice_calls.started[0]["prompt"].turns
    assert {t.text[0] for t in turns} == {"b"}


async def test_fluent_learners_are_not_kept_waiting(russian, outside):
    chat = await direct_chat(russian)
    profile = await russian.community.profile()
    profile.levels = {Language.RUSSIAN: Level.C1}
    await russian.community.save_profile(profile)
    await russian.calls.start(chat.id, "offer")
    assert not outside.voice_calls.started[0]["patient"]


async def test_groups_have_no_calls(russian):
    agents = [a.id for a in await russian.community.agents()][:2]
    group = await russian.community.create_group("g", agents, 0)
    with pytest.raises(InvalidInput):
        await russian.calls.start(group.id, "offer")


async def test_without_a_provider(settings, outside, clock):
    from dataclasses import replace

    from liubovi.bootstrap import build_container

    nobody = replace(outside, voice_calls=None)
    async with build_container(settings, settings.data_dir, nobody, clock) as app:
        await app.community.onboard("", BaseLanguage.ENGLISH, {Language.RUSSIAN: Level.B1})
        assert app.calls.voices is None
        with pytest.raises(ProviderUnavailable):
            await app.calls.start("any", "offer")


async def test_what_was_said_is_written_down_and_not_answered_again(russian, model):
    chat = await direct_chat(russian)
    mine = await russian.chat.write_down(chat.id, " привет ", by_agent=False)
    theirs = await russian.chat.write_down(chat.id, "алло", by_agent=True)
    assert (mine.author_id, mine.text) == (None, "привет")
    assert theirs.author_id == chat.agent_ids[0]
    assert [m.id for m in await russian.chat.history(chat.id)] == [mine.id, theirs.id]
    assert not model.prompts
    assert all(c.unread == 0 for c in await russian.chat.all())
