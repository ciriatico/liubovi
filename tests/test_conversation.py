from datetime import UTC, datetime, timedelta

import pytest

from liubovi.domain.agent import Agent, Role
from liubovi.domain.conversation import (
    Message,
    check_group,
    choose_responders,
    next_speaker,
    who_takes_initiative,
)
from liubovi.domain.errors import InvalidInput
from liubovi.domain.language import Language

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def agent(name, language=Language.RUSSIAN, minutes=60):
    return Agent(name, name, Role.COLLEAGUE, language, "", [], initiative_minutes=minutes)


def message(author, text="hi", initiative=False, at=NOW):
    return Message(f"{author}-{text}", "c", author, author or "", text, at, initiative=initiative)


KATYA, MISHA, OLGA = agent("Катя"), agent("Миша"), agent("Ольга")
GROUP = [KATYA, MISHA, OLGA]


def test_mentioned_agents_answer():
    burst = [message(None, "привет @миша!"), message(None, "как дела?")]
    assert choose_responders(GROUP, burst) == [MISHA]


def test_without_mention_the_quietest_answer():
    history = [message("Катя"), message("Миша"), message(None)]
    assert choose_responders(GROUP, history) == [OLGA, KATYA]


def test_agents_take_turns_and_can_call_each_other():
    history = [message("Ольга"), message("Катя"), message("Миша")]
    assert next_speaker(GROUP, history) is OLGA
    assert next_speaker(GROUP, [*history, message("Миша", "@Катя, а ты?")]) is KATYA
    assert next_speaker([MISHA], history) is None


def test_an_unanswered_opener_blocks_the_next():
    later = NOW + timedelta(days=3)
    assert who_takes_initiative([KATYA], [message("Катя", initiative=True)], later) is None
    assert who_takes_initiative([KATYA], [message("Катя")], later) is KATYA
    answered_by_agents = [message("Катя", initiative=True), message("Миша")]
    assert who_takes_initiative(GROUP, answered_by_agents, later) is None
    assert who_takes_initiative(GROUP, [*answered_by_agents, message(None)], later)


def test_initiative_waits_for_the_interval():
    history = [message("Катя")]
    assert who_takes_initiative([KATYA], history, NOW + timedelta(minutes=59)) is None
    assert who_takes_initiative([agent("x", minutes=0)], [], NOW) is None


def test_groups_speak_one_language():
    with pytest.raises(InvalidInput):
        check_group([KATYA, agent("Kasia", Language.POLISH)])
