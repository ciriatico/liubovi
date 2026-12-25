import aiosqlite

from liubovi.domain.language import Language
from liubovi.domain.profile import ModelRef
from liubovi.infrastructure.persistence import database
from liubovi.infrastructure.persistence.repositories import (
    SqliteAgents,
    SqliteEntries,
    SqliteHeadlines,
    SqliteProfiles,
)


async def test_agents_from_the_first_version_survive_the_upgrade(tmp_path):
    path = tmp_path / "old.db"
    async with aiosqlite.connect(path) as old:
        await old.executescript(database.MIGRATIONS[0] + "PRAGMA user_version = 1;")
        await old.execute(
            "INSERT INTO agents VALUES ('1', 'Катя', 'colleague', 'ru', 'p', '[]', '', 0, NULL, NULL)"
        )
        await old.commit()
    db = await database.open_database(path)
    [agent] = await SqliteAgents(db).all()
    await db.close()
    assert (agent.name, agent.goals, agent.instructions) == ("Катя", "", "")


async def test_profiles_from_before_corrections_still_load(tmp_path):
    db = await database.open_database(tmp_path / "old.db")
    await db.execute(
        "INSERT INTO profile VALUES (1, ?)",
        (
            '{"default_model": {"provider": "local", "model": ""}, "name": "", '
            '"base_language": "en", "levels": {}, "initiative_enabled": true, "onboarded": true}',
        ),
    )
    profile = await SqliteProfiles(db, ModelRef("local")).get()
    await db.close()
    assert (profile.corrections_enabled, profile.correction_model) == (True, None)


async def test_dictionary_entries_from_before_native_definitions_still_load(tmp_path):
    path = tmp_path / "old.db"
    before = await database.open_database(path, database.MIGRATIONS[:4])
    entry = (
        '{"query": "да", "headword": "да", "language": "ru", "base_language": "pt-BR", '
        '"pronunciation": "", "parts_of_speech": [], "synonyms": [], "see_also": [], '
        '"source_url": "", "translated_by": "m"}'
    )
    await before.execute(
        "INSERT INTO entries (language, base_language, query, data) VALUES ('ru', 'pt-BR', 'да', ?)",
        (entry,),
    )
    await before.close()
    db = await database.open_database(path)
    found = await SqliteEntries(db).find("да", Language.RUSSIAN, Language.PORTUGUESE)
    await db.close()
    assert (found.headword, found.explained_in) == ("да", "pt-BR")


async def test_what_was_read_before_is_still_known(tmp_path):
    path = tmp_path / "old.db"
    before = await database.open_database(path, database.MIGRATIONS[:6])
    for name, read_at in (("read", "2026-01-01T00:00:00+00:00"), ("new", None)):
        await before.execute(
            "INSERT INTO headlines (id, language, source, title, summary, url, published_at, "
            "read_at, excerpt) VALUES (?, 'ru', 'A', 't', '', ?, '2026-01-01T00:00:00+00:00', ?, '[]')",
            (name, name, read_at),
        )
    await before.close()
    db = await database.open_database(path)
    stories = await SqliteHeadlines(db).all(Language.RUSSIAN)
    await db.close()
    assert [(s.headline.url, bool(s.headline.read_at)) for s in stories] == [("read", True)]
