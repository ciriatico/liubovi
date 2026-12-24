import logging
from dataclasses import replace

from liubovi.application import prompts, schemas
from liubovi.application.model_access import ModelAccess
from liubovi.application.ports import (
    Clock,
    EntryRepository,
    MessageRepository,
    ProfileRepository,
    ReferenceDictionary,
    WordRepository,
)
from liubovi.domain.errors import InvalidInput, NotFound, ProviderFailed, ProviderUnavailable
from liubovi.domain.language import BaseLanguage, Language
from liubovi.domain.lexicon import Entry, Example, Sense, normalize_query
from liubovi.domain.review import OpenedWord

log = logging.getLogger(__name__)
MAX_QUERY = 80


class DictionaryService:
    """Words come from a reference dictionary. A model only translates definitions:
    it never supplies a form, which a learner has no way to check."""

    def __init__(
        self,
        entries: EntryRepository,
        reference: ReferenceDictionary,
        profiles: ProfileRepository,
        models: ModelAccess,
        words: WordRepository,
        messages: MessageRepository,
        clock: Clock,
    ) -> None:
        self._entries = entries
        self._reference = reference
        self._profiles = profiles
        self._models = models
        self._words = words
        self._messages = messages
        self._clock = clock

    async def open_in(self, message_id: str, word: str, language: Language) -> Entry:
        """Looks up a word the learner clicked on in a message, and remembers it."""
        message = await self._messages.get(message_id)
        entry = await self.look_up(word, language)
        senses = [s for p in entry.parts_of_speech for s in p.senses]
        await self._words.save(
            OpenedWord(
                language=language,
                headword=entry.headword,
                form=word.strip(),
                gloss=senses[0].definition if senses else "",
                message=message,
                opened_at=self._clock.now(),
            )
        )
        return entry

    async def look_up(self, word: str, language: Language, refresh: bool = False) -> Entry:
        query = normalize_query(word)
        if not query or len(query) > MAX_QUERY:
            raise InvalidInput(f"Type a word or expression of up to {MAX_QUERY} characters.")
        base = (await self._profiles.get()).base_language
        if not refresh and (known := await self._entries.find(query, language, base)):
            return known
        entry = await self._reference.find(query, language, base)
        if entry is None:
            raise NotFound(f"“{query}” was not found in {language.english_name}.")
        if base is not BaseLanguage.ENGLISH:
            try:
                entry = await self._translate(entry)
            except (ProviderFailed, ProviderUnavailable) as error:
                # Still useful in English. Not kept, so the next search tries again.
                log.warning("Could not translate “%s”: %s", query, error)
                return entry
        await self._entries.save(entry)
        return entry

    async def recent(self, language: Language, limit: int = 20) -> list[Entry]:
        base = (await self._profiles.get()).base_language
        return await self._entries.recent(language, base, limit)

    async def _translate(self, entry: Entry) -> Entry:
        senses = [s for p in entry.parts_of_speech for s in p.senses]
        texts = [s.definition for s in senses]
        texts += [e.translation for s in senses for e in s.examples if e.translation]
        texts = list(dict.fromkeys(texts))
        data, model = await self._models.write_json(
            prompts.translate_entry(entry, texts), schemas.translations(len(texts))
        )
        translated = dict(zip(texts, schemas.parse_translations(data, len(texts)), strict=True))

        def translate(sense: Sense) -> Sense:
            examples = [Example(e.text, translated.get(e.translation, "")) for e in sense.examples]
            return Sense(translated[sense.definition], examples)

        parts = [replace(p, senses=[translate(s) for s in p.senses]) for p in entry.parts_of_speech]
        return replace(entry, parts_of_speech=parts, translated_by=model)
