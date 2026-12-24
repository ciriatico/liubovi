"""Accounts and sessions live in their own database. Each account's data lives in another."""

from datetime import datetime

from liubovi.domain.account import Account
from liubovi.domain.errors import NotFound
from liubovi.infrastructure.persistence.repositories import Row, _Repository

# One item per schema version. Never edit an item that has shipped: append.
MIGRATIONS = [
    """
    CREATE TABLE accounts (
        id TEXT PRIMARY KEY,
        created_at TEXT NOT NULL,
        password_hash TEXT
    );
    CREATE TABLE sessions (
        token_hash TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        created_at TEXT NOT NULL
    );
    """,
]


class SqliteAccounts(_Repository):
    async def all(self) -> list[Account]:
        return [_account(r) for r in await self._all("SELECT * FROM accounts ORDER BY created_at")]

    async def get(self, account_id: str) -> Account:
        row = await self._one("SELECT * FROM accounts WHERE id = ?", account_id)
        if row is None:
            raise NotFound("Account not found.")
        return _account(row)

    async def save(self, account: Account) -> None:
        values = {
            "id": account.id,
            "created_at": account.created_at.isoformat(),
            "password_hash": account.password_hash,
        }
        await self._upsert("accounts", "id", values)

    async def delete(self, account_id: str) -> None:
        await self._db.execute("DELETE FROM accounts WHERE id = ?", (account_id,))

    async def open_session(self, token_hash: str, account_id: str, now: datetime) -> None:
        await self._db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?)", (token_hash, account_id, now.isoformat())
        )

    async def of_session(self, token_hash: str, since: datetime) -> Account | None:
        row = await self._one(
            "SELECT a.* FROM accounts a JOIN sessions s ON s.account_id = a.id "
            "WHERE s.token_hash = ? AND s.created_at > ?",
            token_hash,
            since.isoformat(),
        )
        return _account(row) if row else None

    async def close_session(self, token_hash: str) -> None:
        await self._db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))

    async def close_sessions(self, account_id: str) -> None:
        await self._db.execute("DELETE FROM sessions WHERE account_id = ?", (account_id,))


def _account(row: Row) -> Account:
    return Account(row["id"], datetime.fromisoformat(row["created_at"]), row["password_hash"])
