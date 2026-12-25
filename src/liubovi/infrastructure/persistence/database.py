from collections.abc import Sequence
from pathlib import Path

import aiosqlite

# One item per schema version. Never edit an item that has shipped: append.
MIGRATIONS = [
    """
    CREATE TABLE profile (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        data TEXT NOT NULL
    );
    CREATE TABLE agents (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        role TEXT NOT NULL,
        language TEXT NOT NULL,
        personality TEXT NOT NULL,
        interests TEXT NOT NULL,
        voice TEXT NOT NULL,
        initiative_minutes INTEGER NOT NULL,
        provider TEXT,
        model TEXT
    );
    CREATE TABLE conversations (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        agent_ids TEXT NOT NULL,
        is_group INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        read_at TEXT
    );
    CREATE TABLE messages (
        position INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        author_id TEXT,
        author_name TEXT NOT NULL,
        text TEXT NOT NULL,
        created_at TEXT NOT NULL,
        audio_id TEXT,
        initiative INTEGER NOT NULL
    );
    CREATE INDEX messages_by_conversation ON messages(conversation_id, position);
    CREATE TABLE entries (
        language TEXT NOT NULL,
        base_language TEXT NOT NULL,
        query TEXT NOT NULL,
        data TEXT NOT NULL,
        saved_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now')),
        PRIMARY KEY (language, base_language, query)
    );
    CREATE TABLE exercises (
        id TEXT PRIMARY KEY,
        teacher_id TEXT NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
        language TEXT NOT NULL,
        level TEXT NOT NULL,
        kind TEXT NOT NULL,
        title TEXT NOT NULL,
        instructions TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TEXT NOT NULL,
        answer TEXT NOT NULL,
        correction TEXT
    );
    """,
    """
    ALTER TABLE agents ADD COLUMN goals TEXT NOT NULL DEFAULT '';
    ALTER TABLE agents ADD COLUMN instructions TEXT NOT NULL DEFAULT '';
    """,
    """
    ALTER TABLE conversations ADD COLUMN banter INTEGER NOT NULL DEFAULT 0;
    UPDATE conversations SET banter = 3 WHERE is_group;
    """,
    """
    CREATE TABLE reviews (
        message_id TEXT PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
        pieces TEXT NOT NULL,
        has_mistakes INTEGER NOT NULL,
        reviewed_by TEXT NOT NULL,
        created_at TEXT NOT NULL,
        dismissed INTEGER NOT NULL
    );
    CREATE TABLE opened_words (
        language TEXT NOT NULL,
        headword TEXT NOT NULL,
        form TEXT NOT NULL,
        gloss TEXT NOT NULL,
        message_id TEXT REFERENCES messages(id) ON DELETE SET NULL,
        opened_at TEXT NOT NULL,
        brought_back INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (language, headword)
    );
    CREATE INDEX opened_words_by_message ON opened_words(message_id);
    """,
    """
    ALTER TABLE entries RENAME COLUMN base_language TO explained_in;
    UPDATE entries SET data = json_remove(
        json_set(data, '$.explained_in', json_extract(data, '$.base_language')), '$.base_language'
    );
    CREATE TABLE editor (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        data TEXT NOT NULL
    );
    CREATE TABLE headlines (
        id TEXT PRIMARY KEY,
        language TEXT NOT NULL,
        source TEXT NOT NULL,
        title TEXT NOT NULL,
        summary TEXT NOT NULL,
        url TEXT NOT NULL,
        published_at TEXT NOT NULL,
        judged_at TEXT,
        place INTEGER,
        reason TEXT,
        read_at TEXT,
        excerpt TEXT NOT NULL,
        paragraphs TEXT,
        difficulty TEXT,
        UNIQUE (language, url)
    );
    CREATE INDEX headlines_by_date ON headlines(language, published_at);
    ALTER TABLE opened_words ADD COLUMN headline_id TEXT
        REFERENCES headlines(id) ON DELETE SET NULL;
    CREATE INDEX opened_words_by_headline ON opened_words(headline_id);
    """,
    "ALTER TABLE headlines ADD COLUMN image TEXT NOT NULL DEFAULT '';",
    """
    CREATE TABLE read_news (
        language TEXT NOT NULL,
        url TEXT NOT NULL,
        read_at TEXT NOT NULL,
        PRIMARY KEY (language, url)
    );
    INSERT INTO read_news SELECT language, url, read_at FROM headlines WHERE read_at IS NOT NULL;
    DELETE FROM headlines WHERE read_at IS NULL AND reason IS NULL;
    ALTER TABLE headlines DROP COLUMN read_at;
    ALTER TABLE headlines DROP COLUMN judged_at;
    """,
    "ALTER TABLE headlines ADD COLUMN interest INTEGER;",
]


async def open_database(
    path: Path | str, migrations: Sequence[str] = MIGRATIONS
) -> aiosqlite.Connection:
    if isinstance(path, Path):
        path.parent.mkdir(parents=True, exist_ok=True)
    db = await aiosqlite.connect(path, isolation_level=None)  # Autocommit.
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA foreign_keys = ON")
    await db.execute("PRAGMA journal_mode = WAL")
    async with db.execute("PRAGMA user_version") as cursor:
        row = await cursor.fetchone()
    version = row[0] if row else 0
    for number, script in enumerate(migrations[version:], start=version + 1):
        await db.executescript(f"BEGIN; {script} PRAGMA user_version = {number}; COMMIT;")
    return db
