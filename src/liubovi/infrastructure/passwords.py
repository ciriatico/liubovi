import asyncio
import hashlib
import hmac
import secrets

# About 50 ms and 16 MB per attempt.
_COST = {"n": 2**14, "r": 8, "p": 1}


class ScryptHasher:
    async def hash(self, password: str) -> str:
        salt = secrets.token_bytes(16)
        return f"scrypt${salt.hex()}${(await self._derive(password, salt)).hex()}"

    async def matches(self, password: str, stored: str) -> bool:
        _, salt, expected = stored.split("$")
        derived = await self._derive(password, bytes.fromhex(salt))
        return hmac.compare_digest(derived, bytes.fromhex(expected))

    async def _derive(self, password: str, salt: bytes) -> bytes:
        return await asyncio.to_thread(hashlib.scrypt, password.encode(), salt=salt, **_COST)
