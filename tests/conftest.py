import pytest

from liubovi.bootstrap import Outside, build_container
from liubovi.config import Settings
from liubovi.domain.language import BaseLanguage, Language, Level
from liubovi.infrastructure.llm.registry import ConfiguredModels
from tests.fakes import (
    FakeCalls,
    FakeClock,
    FakeModel,
    FakeNews,
    FakeSpeech,
    FakeVocabulary,
    wiktionary,
)


@pytest.fixture
def model():
    return FakeModel()


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path, initiative_check_seconds=0, allowed_hosts="testserver")


async def no_pause(_):
    pass


@pytest.fixture
def news(clock):
    return FakeNews(clock)


@pytest.fixture
def outside(model, news):
    speech = FakeSpeech()
    return Outside(
        ConfiguredModels({"local": model}),
        wiktionary(),
        news,
        FakeVocabulary(),
        speech,
        speech,
        FakeCalls(),
        no_pause,
    )


@pytest.fixture
async def app(settings, outside, clock):
    """The real application on a temporary database, with a fake outside world."""
    async with build_container(settings, settings.data_dir, outside, clock) as container:
        yield container


@pytest.fixture
async def russian(app):
    """A learner of Russian with two colleagues and a teacher."""
    await app.community.onboard("Ciri", BaseLanguage.PORTUGUESE, {Language.RUSSIAN: Level.B1})
    for agent in await app.community.templates():
        await app.community.add_agent(agent)
    return app
