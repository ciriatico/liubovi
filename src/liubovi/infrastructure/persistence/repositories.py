import json
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

import aiosqlite

from liubovi.application.ports import Story
from liubovi.domain.agent import Agent, Role
from liubovi.domain.conversation import Conversation, Message
from liubovi.domain.errors import NotFound
from liubovi.domain.exercise import Correction, Exercise, ExerciseKind, Mistake
from liubovi.domain.language import BaseLanguage, Language, Level
from liubovi.domain.lexicon import Entry, Example, InflectionTable, PartOfSpeech, Sense
from liubovi.domain.news import Editor, Headline, Source
from liubovi.domain.profile import Definitions, ModelRef, Profile
from liubovi.domain.reading import Difficulty
from liubovi.domain.review import OpenedWord, Piece, Review

Row = aiosqlite.Row


class _Repository:
    def __init__(self, db: aiosqlite.Connection) -> None:
        self._db = db

    async def _all(self, sql: str, *values: Any) -> list[Row]:
        return list(await self._db.execute_fetchall(sql, values))

    async def _one(self, sql: str, *values: Any) -> Row | None:
        return next(iter(await self._all(sql, *values)), None)

    async def _upsert(self, table: str, key: str, values: dict[str, Any]) -> None:
        """An upsert, not a REPLACE: replacing a row would cascade to its children."""
        columns = ", ".join(values)
        marks = ", ".join("?" * len(values))
        updates = ", ".join(f"{c} = excluded.{c}" for c in values)
        await self._db.execute(
            f"INSERT INTO {table} ({columns}) VALUES ({marks}) "
            f"ON CONFLICT ({key}) DO UPDATE SET {updates}",
            tuple(values.values()),
        )


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class SqliteProfiles(_Repository):
    def __init__(self, db: aiosqlite.Connection, initial_model: ModelRef) -> None:
        super().__init__(db)
        self._initial_model = initial_model

    async def get(self) -> Profile:
        row = await self._one("SELECT data FROM profile WHERE id = 1")
        if row is None:
            return Profile(default_model=self._initial_model)
        data = json.loads(row["data"])
        return Profile(
            default_model=ModelRef(**data["default_model"]),
            name=data["name"],
            base_language=BaseLanguage(data["base_language"]),
            levels={Language(k): Level(v) for k, v in data["levels"].items()},
            initiative_enabled=data["initiative_enabled"],
            onboarded=data["onboarded"],
            # Profiles saved before these existed do not have them.
            corrections_enabled=data.get("corrections_enabled", True),
            correction_model=ModelRef(**model) if (model := data.get("correction_model")) else None,
            definitions=Definitions(data.get("definitions", Definitions.BASE)),
        )

    async def save(self, profile: Profile) -> None:
        await self._upsert("profile", "id", {"id": 1, "data": _json(asdict(profile))})


class SqliteAgents(_Repository):
    async def all(self) -> list[Agent]:
        return [_agent(r) for r in await self._all("SELECT * FROM agents ORDER BY language, rowid")]

    async def get(self, agent_id: str) -> Agent:
        row = await self._one("SELECT * FROM agents WHERE id = ?", agent_id)
        if row is None:
            raise NotFound("Agent not found.")
        return _agent(row)

    async def save(self, agent: Agent) -> None:
        values = asdict(agent)
        del values["model"]
        values["interests"] = _json(agent.interests)
        values["provider"] = agent.model.provider if agent.model else None
        values["model"] = agent.model.model if agent.model else None
        await self._upsert("agents", "id", values)

    async def delete(self, agent_id: str) -> None:
        await self._db.execute("DELETE FROM agents WHERE id = ?", (agent_id,))


def _agent(row: Row) -> Agent:
    return Agent(
        id=row["id"],
        name=row["name"],
        role=Role(row["role"]),
        language=Language(row["language"]),
        personality=row["personality"],
        interests=json.loads(row["interests"]),
        goals=row["goals"],
        instructions=row["instructions"],
        voice=row["voice"],
        initiative_minutes=row["initiative_minutes"],
        model=ModelRef(row["provider"], row["model"] or "") if row["provider"] else None,
    )


class SqliteConversations(_Repository):
    async def all(self) -> list[Conversation]:
        return [_conversation(r) for r in await self._all("SELECT * FROM conversations")]

    async def get(self, conversation_id: str) -> Conversation:
        row = await self._one("SELECT * FROM conversations WHERE id = ?", conversation_id)
        if row is None:
            raise NotFound("Conversation not found.")
        return _conversation(row)

    async def save(self, conversation: Conversation) -> None:
        c = conversation
        await self._upsert(
            "conversations",
            "id",
            {
                "id": c.id,
                "title": c.title,
                "agent_ids": _json(c.agent_ids),
                "is_group": c.is_group,
                "banter": c.banter,
                "created_at": c.created_at.isoformat(),
                "read_at": c.read_at.isoformat() if c.read_at else None,
            },
        )

    async def delete(self, conversation_id: str) -> None:
        await self._db.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))


def _conversation(row: Row) -> Conversation:
    return Conversation(
        id=row["id"],
        title=row["title"],
        agent_ids=json.loads(row["agent_ids"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        is_group=bool(row["is_group"]),
        banter=row["banter"],
        read_at=_time(row["read_at"]),
    )


class SqliteMessages(_Repository):
    async def add(self, message: Message) -> None:
        values = asdict(message) | {"created_at": message.created_at.isoformat()}
        try:
            await self._upsert("messages", "id", values)
        except aiosqlite.IntegrityError as error:
            raise NotFound("Conversation not found.") from error

    async def get(self, message_id: str) -> Message:
        row = await self._one("SELECT * FROM messages WHERE id = ?", message_id)
        if row is None:
            raise NotFound("Message not found.")
        return _message(row)

    async def latest(self, conversation_id: str, limit: int) -> list[Message]:
        rows = await self._all(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY position DESC LIMIT ?",
            conversation_id,
            limit,
        )
        return [_message(r) for r in reversed(rows)]

    async def count_unread(self, conversation: Conversation) -> int:
        row = await self._one(
            "SELECT count(*) AS total FROM messages "
            "WHERE conversation_id = ? AND author_id IS NOT NULL AND created_at > ?",
            conversation.id,
            conversation.read_at.isoformat() if conversation.read_at else "",
        )
        return row["total"] if row else 0


def _message(row: Row) -> Message:
    return Message(
        id=row["id"],
        conversation_id=row["conversation_id"],
        author_id=row["author_id"],
        author_name=row["author_name"],
        text=row["text"],
        created_at=datetime.fromisoformat(row["created_at"]),
        audio_id=row["audio_id"],
        initiative=bool(row["initiative"]),
    )


class SqliteEntries(_Repository):
    async def find(self, query: str, language: Language, explained_in: Language) -> Entry | None:
        row = await self._one(
            "SELECT data FROM entries WHERE language = ? AND explained_in = ? AND query = ?",
            language,
            explained_in,
            query,
        )
        return _entry(json.loads(row["data"])) if row else None

    async def save(self, entry: Entry) -> None:
        await self._db.execute(
            "INSERT OR REPLACE INTO entries (language, explained_in, query, data) "
            "VALUES (?, ?, ?, ?)",
            (entry.language, entry.explained_in, entry.query, _json(asdict(entry))),
        )

    async def recent(self, language: Language, limit: int) -> list[Entry]:
        rows = await self._all(
            "SELECT data, max(saved_at) AS latest FROM entries WHERE language = ? "
            "GROUP BY query ORDER BY latest DESC LIMIT ?",
            language,
            limit,
        )
        return [_entry(json.loads(r["data"])) for r in rows]


def _entry(data: dict[str, Any]) -> Entry:
    return Entry(
        query=data["query"],
        headword=data["headword"],
        language=Language(data["language"]),
        explained_in=Language(data["explained_in"]),
        pronunciation=data["pronunciation"],
        parts_of_speech=[
            PartOfSpeech(
                name=p["name"],
                grammar=p["grammar"],
                senses=[
                    Sense(s["definition"], [Example(**e) for e in s["examples"]])
                    for s in p["senses"]
                ],
                inflections=[
                    InflectionTable(t["title"], [(label, form) for label, form in t["rows"]])
                    for t in p["inflections"]
                ],
            )
            for p in data["parts_of_speech"]
        ],
        synonyms=data["synonyms"],
        see_also=data["see_also"],
        source_url=data["source_url"],
        translated_by=data["translated_by"],
    )


class SqliteReviews(_Repository):
    async def save(self, review: Review) -> None:
        values = {
            "message_id": review.message_id,
            "pieces": _json([asdict(p) for p in review.pieces]),
            "has_mistakes": review.has_mistakes,
            "reviewed_by": review.reviewed_by,
            "created_at": review.created_at.isoformat(),
            "dismissed": review.dismissed,
        }
        try:
            await self._upsert("reviews", "message_id", values)
        except aiosqlite.IntegrityError as error:
            raise NotFound("Message not found.") from error

    async def of_conversation(self, conversation_id: str) -> list[Review]:
        rows = await self._all(
            "SELECT r.* FROM reviews r JOIN messages m ON m.id = r.message_id "
            "WHERE m.conversation_id = ? ORDER BY m.position",
            conversation_id,
        )
        return [_review(r) for r in rows]

    async def pending(self, limit: int) -> list[Review]:
        rows = await self._all(
            "SELECT r.* FROM reviews r JOIN messages m ON m.id = r.message_id "
            "WHERE r.has_mistakes AND NOT r.dismissed ORDER BY m.position DESC LIMIT ?",
            limit,
        )
        return [_review(r) for r in rows]

    async def dismiss(self, message_id: str) -> None:
        await self._db.execute(
            "UPDATE reviews SET dismissed = 1 WHERE message_id = ?", (message_id,)
        )


def _review(row: Row) -> Review:
    return Review(
        message_id=row["message_id"],
        pieces=[Piece(**p) for p in json.loads(row["pieces"])],
        reviewed_by=row["reviewed_by"],
        created_at=datetime.fromisoformat(row["created_at"]),
        dismissed=bool(row["dismissed"]),
    )


class SqliteWords(_Repository):
    async def save(self, word: OpenedWord) -> None:
        values = {
            "language": word.language,
            "headword": word.headword,
            "form": word.form,
            "gloss": word.gloss,
            "message_id": word.message.id if word.message else None,
            "headline_id": word.headline.id if word.headline else None,
            "opened_at": word.opened_at.isoformat(),
            "brought_back": 0,
        }
        await self._upsert("opened_words", "language, headword", values)

    async def latest(self, limit: int) -> list[OpenedWord]:
        rows = await self._all("SELECT * FROM opened_words ORDER BY opened_at DESC LIMIT ?", limit)
        return [await self._word(r) for r in rows]

    async def delete(self, language: Language, headword: str) -> None:
        await self._db.execute(
            "DELETE FROM opened_words WHERE language = ? AND headword = ?", (language, headword)
        )

    async def take_to_bring_back(self, language: Language, limit: int) -> list[OpenedWord]:
        rows = await self._all(
            "SELECT * FROM opened_words WHERE language = ? "
            "ORDER BY brought_back, opened_at DESC LIMIT ?",
            language,
            limit,
        )
        for row in rows:
            await self._db.execute(
                "UPDATE opened_words SET brought_back = brought_back + 1 "
                "WHERE language = ? AND headword = ?",
                (row["language"], row["headword"]),
            )
        return [await self._word(r) for r in rows]

    async def _word(self, row: Row) -> OpenedWord:
        message = await self._one("SELECT * FROM messages WHERE id = ?", row["message_id"])
        headline = await self._one(
            "SELECT h.*, r.read_at FROM headlines h LEFT JOIN read_news r USING (language, url) "
            "WHERE h.id = ?",
            row["headline_id"],
        )
        return OpenedWord(
            language=Language(row["language"]),
            headword=row["headword"],
            form=row["form"],
            gloss=row["gloss"],
            opened_at=datetime.fromisoformat(row["opened_at"]),
            message=_message(message) if message else None,
            headline=_headline(headline) if headline else None,
        )


class SqliteEditors(_Repository):
    async def get(self) -> Editor:
        row = await self._one("SELECT data FROM editor WHERE id = 1")
        if row is None:
            return Editor()
        data = json.loads(row["data"])
        return Editor(
            name=data["name"],
            likes=data["likes"],
            avoids=data["avoids"],
            model=ModelRef(**data["model"]) if data["model"] else None,
            sources={Language(k): [Source(**s) for s in v] for k, v in data["sources"].items()},
        )

    async def save(self, editor: Editor) -> None:
        await self._upsert("editor", "id", {"id": 1, "data": _json(asdict(editor))})


class SqliteHeadlines(_Repository):
    _SELECT = "SELECT h.*, r.read_at FROM headlines h LEFT JOIN read_news r USING (language, url)"

    async def get(self, headline_id: str) -> Story:
        row = await self._one(f"{self._SELECT} WHERE h.id = ?", headline_id)
        if row is None:
            raise NotFound("This piece of news is no longer here.")
        return _story(row)

    async def all(self, language: Language) -> list[Story]:
        rows = await self._all(
            f"{self._SELECT} WHERE h.language = ? "
            "ORDER BY h.reason IS NULL, h.place, h.published_at DESC",
            language,
        )
        return [_story(r) for r in rows]

    async def replace(self, language: Language, stories: list[Story]) -> None:
        for place, story in enumerate(stories):
            # Only the picks have an order of their own.
            order = None if story.headline.reason is None else place
            await self._upsert("headlines", "id", _story_values(story) | {"place": order})
        await self._db.execute(
            "DELETE FROM headlines WHERE language = ? "
            "AND id NOT IN (SELECT value FROM json_each(?))",
            (language, _json([s.headline.id for s in stories])),
        )

    async def update(self, story: Story) -> None:
        await self._db.execute(
            "UPDATE headlines SET paragraphs = ?, difficulty = ?, image = ? WHERE id = ?",
            (
                _json(story.paragraphs),
                story.headline.difficulty,
                story.headline.image,
                story.headline.id,
            ),
        )

    async def mark_read(self, headline: Headline, now: datetime) -> None:
        await self._db.execute(
            "INSERT OR IGNORE INTO read_news (language, url, read_at) VALUES (?, ?, ?)",
            (headline.language, headline.url, _utc(now)),
        )

    async def read(self, language: Language) -> dict[str, datetime]:
        rows = await self._all("SELECT url, read_at FROM read_news WHERE language = ?", language)
        return {r["url"]: datetime.fromisoformat(r["read_at"]) for r in rows}

    async def forget_read(self, before: datetime) -> None:
        await self._db.execute(
            "DELETE FROM read_news WHERE read_at < ? AND NOT EXISTS (SELECT 1 FROM headlines h "
            "WHERE h.language = read_news.language AND h.url = read_news.url)",
            (_utc(before),),
        )


def _utc(moment: datetime) -> str:
    """Sites write dates in their own time zones, and these are compared as text."""
    return moment.astimezone(UTC).isoformat()


def _story(row: Row) -> Story:
    paragraphs = json.loads(row["paragraphs"]) if row["paragraphs"] else []
    return Story(_headline(row), json.loads(row["excerpt"]), paragraphs)


def _story_values(story: Story) -> dict[str, Any]:
    values = asdict(story.headline)
    del values["read_at"]  # Kept apart, because it outlives the news.
    return values | {
        "published_at": _utc(story.headline.published_at),
        "excerpt": _json(story.excerpt),
        "paragraphs": _json(story.paragraphs),
    }


def _headline(row: Row) -> Headline:
    return Headline(
        id=row["id"],
        language=Language(row["language"]),
        source=row["source"],
        title=row["title"],
        summary=row["summary"],
        url=row["url"],
        published_at=datetime.fromisoformat(row["published_at"]),
        reason=row["reason"],
        interest=row["interest"],
        read_at=_time(row["read_at"]),
        difficulty=Difficulty(row["difficulty"]) if row["difficulty"] else None,
        image=row["image"],
    )


class SqliteExercises(_Repository):
    async def all(self) -> list[Exercise]:
        rows = await self._all("SELECT * FROM exercises ORDER BY created_at DESC")
        return [_exercise(r) for r in rows]

    async def get(self, exercise_id: str) -> Exercise:
        row = await self._one("SELECT * FROM exercises WHERE id = ?", exercise_id)
        if row is None:
            raise NotFound("Exercise not found.")
        return _exercise(row)

    async def save(self, exercise: Exercise) -> None:
        values = asdict(exercise) | {"created_at": exercise.created_at.isoformat()}
        values["correction"] = _json(values["correction"]) if exercise.correction else None
        await self._upsert("exercises", "id", values)


def _exercise(row: Row) -> Exercise:
    correction = json.loads(row["correction"]) if row["correction"] else None
    if correction:
        correction["mistakes"] = [Mistake(**m) for m in correction["mistakes"]]
    return Exercise(
        id=row["id"],
        teacher_id=row["teacher_id"],
        language=Language(row["language"]),
        level=Level(row["level"]),
        kind=ExerciseKind(row["kind"]),
        title=row["title"],
        instructions=row["instructions"],
        content=row["content"],
        created_at=datetime.fromisoformat(row["created_at"]),
        answer=row["answer"],
        correction=Correction(**correction) if correction else None,
    )
