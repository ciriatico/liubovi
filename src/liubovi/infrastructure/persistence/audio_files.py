import asyncio
import re
from pathlib import Path

from liubovi.application.ports import Audio


class FileAudioStore:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    async def save(self, audio_id: str, audio: Audio) -> None:
        path = self._path(audio_id)

        def write() -> None:
            self._folder.mkdir(parents=True, exist_ok=True)
            path.with_suffix(".type").write_text(audio.content_type)
            path.write_bytes(audio.data)

        await asyncio.to_thread(write)

    async def find(self, audio_id: str) -> Audio | None:
        path = self._path(audio_id)

        def read() -> Audio | None:
            if not path.exists():
                return None
            return Audio(path.read_bytes(), path.with_suffix(".type").read_text())

        return await asyncio.to_thread(read)

    def _path(self, audio_id: str) -> Path:
        if not re.fullmatch(r"[\w-]+", audio_id):
            raise ValueError("Invalid audio id")
        return self._folder / f"{audio_id}.audio"
