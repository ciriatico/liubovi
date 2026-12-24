import aiosqlite

from liubovi.domain.profile import ModelRef
from liubovi.infrastructure.persistence import database
from liubovi.infrastructure.persistence.repositories import SqliteAgents, SqliteProfiles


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
