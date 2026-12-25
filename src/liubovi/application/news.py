import asyncio
import logging
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import timedelta
from uuid import uuid4

from liubovi.application import prompts, schemas
from liubovi.application.model_access import ModelAccess
from liubovi.application.news_sources import SUGGESTED_SOURCES
from liubovi.application.ports import (
    Clock,
    EditorRepository,
    FoundHeadline,
    HeadlineRepository,
    NewsReader,
    ProfileRepository,
    Story,
    Vocabulary,
)
from liubovi.domain.errors import LiuboviError
from liubovi.domain.language import Language
from liubovi.domain.news import MAX_INTEREST, Editor, Headline, Source, share_out
from liubovi.domain.reading import difficulty, distance

log = logging.getLogger(__name__)

RECENT = timedelta(days=2)
# No feed brings back anything older than RECENT: from then on, there is no need to remember it.
READ_REMEMBERED = timedelta(days=7)
# What fits, title by title, in the short memory that local models have by default.
MAX_CANDIDATES = 40
# The editor chooses more than are shown, so that the ones that suit the learner's level stay.
MAX_CHOSEN = 12
MAX_PICKS = 8
MAX_SHOWN = 20
# The ones already read, if the sites still have them, come on top of those.
MAX_READ_SHOWN = 10
# Pages read, and seconds spent on it, to tell how hard each one is.
MAX_MEASURED = 28
MEASURING_TIME = 20
# With this many headlines, something must interest the reader.
ENOUGH_TO_CHOOSE = 10


@dataclass(frozen=True)
class NewsPage:
    picks: list[Headline]
    others: list[Headline]
    # After a refresh: the sources that did not answer, and why the editor could not choose.
    silent_sources: list[str] = field(default_factory=list)
    editor_problem: str = ""


@dataclass(frozen=True)
class Article:
    headline: Headline
    # Empty when neither the site nor its feed hands the text over.
    paragraphs: list[str]
    # False when it is only what the feed has.
    whole: bool


class NewsService:
    """An editor goes through the headlines, and the learner chooses what to read."""

    def __init__(
        self,
        editors: EditorRepository,
        headlines: HeadlineRepository,
        reader: NewsReader,
        vocabulary: Vocabulary,
        profiles: ProfileRepository,
        models: ModelAccess,
        clock: Clock,
    ) -> None:
        self._editors = editors
        self._headlines = headlines
        self._reader = reader
        self._vocabulary = vocabulary
        self._profiles = profiles
        self._models = models
        self._clock = clock
        self._locks: defaultdict[Language, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def editor(self) -> Editor:
        """With the sources of every language, the suggested ones included."""
        editor = await self._editors.get()
        return replace(editor, sources=SUGGESTED_SOURCES | editor.sources)

    async def save_editor(self, editor: Editor) -> Editor:
        # Only what differs from the suggestions is kept, so that these can still improve.
        own = {k: v for k, v in editor.sources.items() if v != SUGGESTED_SOURCES[k]}
        await self._editors.save(replace(editor, sources=own))
        return await self.editor()

    async def find_source(self, address: str) -> Source:
        """The feed of a site, from the address of either."""
        return await self._reader.find_source(address.strip())

    async def page(self, language: Language) -> NewsPage:
        headlines = [s.headline for s in await self._headlines.all(language)]
        return NewsPage(
            [h for h in headlines if h.reason is not None],
            [h for h in headlines if h.reason is None],
        )

    async def refresh(self, language: Language) -> NewsPage:
        """What the sites have right now takes the place of what was there."""
        async with self._locks[language]:
            editor = await self.editor()
            stories, silent = await self._fetch(editor.sources[language], language)
            if silent and not stories:  # Better the news of before than none.
                return replace(await self.page(language), silent_sources=silent)
            read = [s for s in stories.values() if s.headline.read_at]
            new = {url: s for url, s in stories.items() if not s.headline.read_at}
            chosen: dict[str, str] = {}
            problem = ""
            try:
                chosen = await self._choose(editor, language, [s.headline for s in new.values()])
            except LiuboviError as error:
                # The headlines are there anyway, and the next refresh asks again.
                log.warning("The editor could not choose: %s", error)
                problem = str(error)
            others = [h.url for h in share_out(s.headline for s in new.values())]
            urls = list(dict.fromkeys([*chosen, *others]))[:MAX_MEASURED]
            await self._measure(new, urls)
            shown = await self._select(new, urls, chosen, language)
            if not problem:  # A model that has just failed is not worth another wait.
                shown = await self._rate(editor, language, shown)
            read.sort(key=lambda s: s.headline.published_at, reverse=True)
            await self._headlines.replace(language, shown + read[:MAX_READ_SHOWN])
            await self._headlines.forget_read(before=self._clock.now() - READ_REMEMBERED)
            return replace(await self.page(language), silent_sources=silent, editor_problem=problem)

    async def _fetch(
        self, sources: Sequence[Source], language: Language
    ) -> tuple[dict[str, Story], list[str]]:
        """The stories by address, and the sources that did not answer."""
        answers = await asyncio.gather(
            *(self._reader.headlines(s) for s in sources), return_exceptions=True
        )
        oldest = self._clock.now() - RECENT
        # Known stories keep their text: their pages are not asked for again.
        known = {s.headline.url: s for s in await self._headlines.all(language)}
        read = await self._headlines.read(language)
        stories: dict[str, Story] = {}
        silent = []
        for source, answer in zip(sources, answers, strict=True):
            if isinstance(answer, LiuboviError):
                log.warning("No news from %s: %s", source.name, answer)
                silent.append(source.name)
            elif isinstance(answer, BaseException):
                raise answer
            else:
                for found in answer:
                    if found.published_at > oldest and found.url not in stories:
                        story = known.get(found.url) or _story(found, source, language)
                        headline = replace(story.headline, reason=None, read_at=read.get(found.url))
                        stories[found.url] = replace(story, headline=headline)
        return stories, silent

    async def _choose(
        self, editor: Editor, language: Language, headlines: Sequence[Headline]
    ) -> dict[str, str]:
        """Address -> why the reader would like it, best first."""
        candidates = share_out(headlines, MAX_CANDIDATES)
        if not candidates:
            return {}
        data, _ = await self._models.write_json(
            prompts.pick_headlines(
                editor, await self._profiles.get(), language, candidates, MAX_CHOSEN
            ),
            schemas.picks(at_least_one=len(candidates) >= ENOUGH_TO_CHOOSE),
            ref=editor.model,
        )
        chosen: dict[str, str] = {}
        for number, reason in schemas.parse_picks(data):
            # Small models may answer with a number that is not on the list.
            if 1 <= number <= len(candidates) and len(chosen) < MAX_CHOSEN:
                chosen.setdefault(candidates[number - 1].url, reason)
        return chosen

    async def _rate(self, editor: Editor, language: Language, stories: list[Story]) -> list[Story]:
        """How much each one should interest the reader, for whoever wants them in that order."""
        if not stories or not (editor.likes or editor.avoids):
            return [_with_interest(s, None) for s in stories]
        try:
            data, _ = await self._models.write_json(
                prompts.rate_headlines(editor, language, [s.headline for s in stories]),
                schemas.RATINGS,
                ref=editor.model,
            )
            ratings = dict(schemas.parse_ratings(data))
        except LiuboviError as error:
            log.warning("The headlines could not be rated: %s", error)
            ratings = {}
        return [_with_interest(s, ratings.get(number)) for number, s in enumerate(stories, 1)]

    async def _measure(self, stories: dict[str, Story], urls: Sequence[str]) -> None:
        """Finds out how hard they are. One page at a time from each site."""
        by_source: defaultdict[str, list[str]] = defaultdict(list)
        for url in urls:
            if stories[url].headline.difficulty is None:
                by_source[stories[url].headline.source].append(url)
        if not by_source:
            return
        language = stories[urls[0]].headline.language
        await self._vocabulary.ranks(language)  # Slow the first time: not on the clock.

        async def go_through(waiting: list[str]) -> None:
            for url in waiting:
                # What the feed brought is often enough, and spares the site a visit.
                story = await self._rated(stories[url], stories[url].excerpt)
                if story.headline.difficulty is None:
                    story, _ = await self._read(story)
                stories[url] = story

        try:
            async with asyncio.timeout(MEASURING_TIME):
                await asyncio.gather(*(go_through(waiting) for waiting in by_source.values()))
        except TimeoutError:
            log.warning("Some sites took too long: not every headline was measured")

    async def _select(
        self,
        stories: dict[str, Story],
        urls: Sequence[str],
        chosen: dict[str, str],
        language: Language,
    ) -> list[Story]:
        """A few, starting with the ones that suit the learner's level."""
        level = (await self._profiles.get()).levels.get(language)
        by_level = sorted(urls, key=lambda u: distance(stories[u].headline.difficulty, level))
        picks = [u for u in by_level if u in chosen][:MAX_PICKS]
        others = [u for u in by_level if u not in picks][: MAX_SHOWN - len(picks)]
        return [
            replace(stories[u], headline=replace(stories[u].headline, reason=chosen[u]))
            for u in picks
        ] + [stories[u] for u in others]

    async def open(self, headline_id: str) -> Article:
        story, whole = await self._read(await self._headlines.get(headline_id))
        await self._headlines.update(story)
        await self._headlines.mark_read(story.headline, self._clock.now())
        return Article(story.headline, story.paragraphs or story.excerpt, whole)

    async def _read(self, story: Story) -> tuple[Story, bool]:
        """With its text, and whether it is the whole article.

        It comes from the site the first time. Some sites only let people in: then there is what
        they chose to publish in their feed.
        """
        if story.paragraphs:
            return story, True
        headline = story.headline
        try:
            article = await self._reader.article(headline.url, headline.title)
        except LiuboviError as error:
            log.warning("Could not read %s: %s", headline.url, error)
            return await self._rated(story, story.excerpt), False
        # The picture of the page is larger than what feeds have.
        headline = replace(headline, image=article.image or headline.image)
        story = replace(story, headline=headline, paragraphs=article.paragraphs)
        return await self._rated(story, story.paragraphs or story.excerpt), bool(story.paragraphs)

    async def _rated(self, story: Story, paragraphs: Sequence[str]) -> Story:
        headline = story.headline
        ranks = await self._vocabulary.ranks(headline.language)
        found = difficulty(paragraphs, headline.language, ranks)
        return replace(story, headline=replace(headline, difficulty=found))


def _with_interest(story: Story, interest: int | None) -> Story:
    if interest is not None:
        interest = min(max(interest, 0), MAX_INTEREST)
    return replace(story, headline=replace(story.headline, interest=interest))


def _story(found: FoundHeadline, source: Source, language: Language) -> Story:
    headline = Headline(
        id=uuid4().hex,
        language=language,
        source=source.name,
        title=found.title,
        summary=found.summary,
        url=found.url,
        published_at=found.published_at,
        image=found.image,
    )
    return Story(headline, found.excerpt)
