import asyncio

import pytest

from liubovi.application.ports import Audio
from liubovi.domain.errors import InvalidInput, NotFound


async def direct(app, name="Катя"):
    return next(s.conversation for s in await app.chat.all() if s.conversation.title == name)


async def texts(app, conversation):
    return [m.text for m in await app.chat.history(conversation.id)]


async def test_agent_replies_and_the_message_is_unread(russian, model):
    chat = await direct(russian)
    with russian.events.subscribe() as queue:
        await russian.chat.send_text(chat.id, "привет")
        await russian.chat.reply(chat.id)
        types = [queue.get_nowait().type for _ in range(queue.qsize())]
    assert types == ["message", "typing", "message"]
    assert await texts(russian, chat) == ["привет", "reply 1"]
    summary = (await russian.chat.all())[0]
    assert (summary.conversation.id, summary.unread) == (chat.id, 1)
    await russian.chat.mark_read(chat.id)
    assert (await russian.chat.all())[0].unread == 0
    assert "Russian at CEFR level B1" in model.prompts[0].system


async def test_a_burst_gets_one_answer(russian, model):
    chat = await direct(russian)
    await russian.chat.send_text(chat.id, "one")
    await russian.chat.send_text(chat.id, "two")
    await asyncio.gather(russian.chat.reply(chat.id), russian.chat.reply(chat.id))
    assert await texts(russian, chat) == ["one", "two", "reply 1"]


async def test_a_message_sent_while_the_agent_writes_is_answered(russian, model):
    chat = await direct(russian)
    await russian.chat.send_text(chat.id, "one")
    model.on_write = lambda: russian.chat.send_text(chat.id, "two")
    await russian.chat.reply(chat.id)
    await russian.chat.reply(chat.id)
    assert await texts(russian, chat) == ["one", "two", "reply 1", "reply 2"]


async def test_a_failed_reply_is_reported_and_can_be_retried(russian, model):
    chat = await direct(russian)
    await russian.chat.send_text(chat.id, "one")
    model.failing = True
    with russian.events.subscribe() as queue:
        await russian.chat.reply(chat.id)
        assert [queue.get_nowait().type for _ in range(2)] == ["typing", "reply_failed"]
    model.failing = False
    await russian.chat.retry(chat.id, chat.agent_ids[0])
    assert await texts(russian, chat) == ["one", "reply 2"]


async def test_in_a_group_each_agent_sees_the_previous_one(russian, model):
    agents = await russian.community.agents()
    group = await russian.community.create_group("", [a.id for a in agents], banter=0)
    await russian.chat.send_text(group.id, "всем привет")
    await russian.chat.reply(group.id)
    assert await texts(russian, group) == ["всем привет", "reply 1", "reply 2"]
    assert f"[{agents[0].name}] reply 1" in model.prompts[1].turns[-1].text


async def test_colleagues_write_first_once(russian, model):
    assert await russian.chat.take_initiatives() == 2  # The teacher does not.
    russian_chat = await direct(russian)
    assert await russian.chat.take_initiatives() == 0
    assert (await russian.chat.history(russian_chat.id))[0].initiative


async def test_a_failing_provider_is_left_alone_for_a_while(russian, model, clock):
    model.failing = True
    await russian.chat.take_initiatives()
    calls = len(model.prompts)
    await russian.chat.take_initiatives()
    assert len(model.prompts) == calls
    model.failing = False
    clock.advance(minutes=16)
    assert await russian.chat.take_initiatives() == 2


async def test_audio_in_and_out(russian):
    chat = await direct(russian)
    sent = await russian.chat.send_audio(chat.id, Audio(b"opus", "audio/webm"))
    assert sent.text == "heard in ru"
    assert (await russian.chat.audio_of(sent.id)).data == b"opus"
    await russian.chat.reply(chat.id)
    answer = (await russian.chat.history(chat.id))[-1]
    assert (await russian.chat.audio_of(answer.id)).data == b"reply 1"


async def test_removing_an_agent_shrinks_its_groups(russian):
    a, b, c = await russian.community.agents()
    group = await russian.community.create_group("trio", [a.id, b.id, c.id])
    await russian.community.remove_agent(a.id)
    assert (await direct(russian, "trio")).agent_ids == [b.id, c.id]
    await russian.community.remove_agent(b.id)
    with pytest.raises(NotFound):
        await russian.chat.history(group.id)


async def test_a_copied_speaker_name_is_removed(russian, model):
    async def write(prompt, name):
        return "[Ciri] привет"

    model.write = write
    chat = await direct(russian)
    await russian.chat.send_text(chat.id, "hi")
    await russian.chat.reply(chat.id)
    assert await texts(russian, chat) == ["hi", "привет"]


async def test_goals_and_instructions_reach_the_model(russian, model):
    agent = (await russian.community.agents())[0]
    agent.goals, agent.instructions = "practise the past", "correct everything"
    await russian.community.update_agent(agent)
    chat = await direct(russian, agent.name)
    await russian.chat.send_text(chat.id, "hi")
    await russian.chat.reply(chat.id)
    system = model.prompts[0].system
    assert "practise the past" in system
    assert "correct everything" in system


async def group_of(app, banter):
    agents = await app.community.agents()
    return await app.community.create_group("trio", [a.id for a in agents], banter)


async def authors(app, conversation):
    return [m.author_name for m in await app.chat.history(conversation.id)]


async def test_agents_talk_among_themselves(russian, model):
    group = await group_of(russian, banter=3)
    await russian.chat.send_text(group.id, "привет")
    await russian.chat.reply(group.id)
    names = await authors(russian, group)
    assert len(names) == 1 + 2 + 3
    assert all(a != b for a, b in zip(names, names[1:], strict=False))
    notes = [p.turns[-1].text for p in model.prompts]
    assert ["Now talk to" in n for n in notes] == [False, False, True, True, True]
    assert ["bring Ciri into" in n for n in notes] == [False] * 4 + [True]


async def test_they_stop_when_the_learner_steps_in(russian, model):
    group = await group_of(russian, banter=12)
    await russian.chat.send_text(group.id, "привет")

    async def step_in():
        model.on_write = None
        await russian.chat.send_text(group.id, "а я?")

    write = model.write

    async def write_and_step_in(prompt, name):
        if len(model.prompts) == 3:
            await step_in()
        return await write(prompt, name)

    model.write = write_and_step_in
    await russian.chat.reply(group.id)
    # The message being written still arrives. The next one is for the learner.
    assert [m.from_learner for m in await russian.chat.history(group.id)] == [
        True, False, False, False, True, False,
    ]  # fmt: skip


async def test_the_learner_can_ask_for_more(russian):
    group = await group_of(russian, banter=0)
    await asyncio.gather(russian.chat.carry_on(group.id), russian.chat.carry_on(group.id))
    assert len(await authors(russian, group)) == 3
    with pytest.raises(InvalidInput):
        await russian.chat.carry_on((await direct(russian)).id)


async def test_an_opener_in_a_group_gets_answers_once(russian):
    group = await group_of(russian, banter=3)
    await russian.chat.take_initiatives()
    assert len(await authors(russian, group)) == 1 + 3
    assert await russian.chat.take_initiatives() == 0


async def test_editing_a_group(russian):
    group = await group_of(russian, banter=3)
    a, b, _ = group.agent_ids
    edited = await russian.community.update_group(group.id, "duo", [a, b], 0)
    assert await russian.community.update_group(group.id, "", [b, a], 6)
    assert (edited.title, edited.agent_ids, edited.banter) == ("duo", [a, b], 0)
