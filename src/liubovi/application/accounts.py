import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta
from uuid import uuid4

from liubovi.application.ports import AccountRepository, Clock, PasswordHasher, Spaces
from liubovi.domain.account import Account, check_password
from liubovi.domain.errors import InvalidInput, NotSignedIn, WrongPassword
from liubovi.domain.language import BaseLanguage, Language, Level

SESSION_LIFE = timedelta(days=365)


@dataclass(frozen=True)
class AccountSummary:
    """What the screen where an account is chosen shows, before anyone signs in."""

    id: str
    name: str
    base_language: BaseLanguage
    languages: list[Language]
    has_password: bool


def _digest(token: str) -> str:
    """Tokens are random, so a plain hash is enough to keep them out of the database."""
    return hashlib.sha256(token.encode()).hexdigest()


class AccountService:
    def __init__(
        self, accounts: AccountRepository, spaces: Spaces, hasher: PasswordHasher, clock: Clock
    ) -> None:
        self._accounts = accounts
        self._spaces = spaces
        self._hasher = hasher
        self._clock = clock

    async def all(self) -> list[AccountSummary]:
        summaries = []
        for account in await self._accounts.all():
            profile = await self._spaces.profile(account.id)
            summaries.append(
                AccountSummary(
                    account.id,
                    profile.name,
                    profile.base_language,
                    list(profile.levels),
                    account.password_hash is not None,
                )
            )
        return summaries

    async def create(
        self,
        name: str,
        base_language: BaseLanguage,
        levels: dict[Language, Level],
        password: str = "",
    ) -> str:
        """Returns the token of a session already open in the new account."""
        if not levels:
            raise InvalidInput("Choose at least one language.")
        account = Account(uuid4().hex, self._clock.now(), await self._hash(password))
        # The account is saved last: until then, a failure leaves nothing to clean up in the list.
        await self._spaces.prepare(account.id, name, base_language, levels)
        await self._accounts.save(account)
        return await self._open_session(account)

    async def enter(self, account_id: str, password: str = "") -> str:
        account = await self._accounts.get(account_id)
        await self._verify(account, password)
        return await self._open_session(account)

    async def current(self, token: str | None) -> Account:
        since = self._clock.now() - SESSION_LIFE
        account = await self._accounts.of_session(_digest(token), since) if token else None
        if account is None:
            raise NotSignedIn("Choose an account first.")
        return account

    async def leave(self, token: str) -> None:
        await self._accounts.close_session(_digest(token))

    async def change_password(self, account: Account, current: str, new: str) -> str:
        """An empty new password removes it. Signs every other browser out."""
        await self._verify(account, current)
        account.password_hash = await self._hash(new)
        await self._accounts.save(account)
        await self._accounts.close_sessions(account.id)
        return await self._open_session(account)

    async def delete(self, account: Account, password: str) -> None:
        await self._verify(account, password)
        await self._accounts.delete(account.id)
        await self._spaces.erase(account.id)

    async def _hash(self, password: str) -> str | None:
        if not password:
            return None
        check_password(password)
        return await self._hasher.hash(password)

    async def _verify(self, account: Account, password: str) -> None:
        stored = account.password_hash
        if stored is not None and not await self._hasher.matches(password, stored):
            raise WrongPassword("Wrong password.")

    async def _open_session(self, account: Account) -> str:
        token = secrets.token_urlsafe(32)
        await self._accounts.open_session(_digest(token), account.id, self._clock.now())
        return token
