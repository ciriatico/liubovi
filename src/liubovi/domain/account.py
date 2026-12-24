from dataclasses import dataclass
from datetime import datetime

from liubovi.domain.errors import InvalidInput

MIN_PASSWORD = 8


@dataclass
class Account:
    """Someone's own space: profile, agents, conversations. Its name is the profile's."""

    id: str
    created_at: datetime
    # None opens without asking for anything.
    password_hash: str | None = None


def check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise InvalidInput(f"A password needs at least {MIN_PASSWORD} characters.")
