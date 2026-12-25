import asyncio
from collections import defaultdict
from collections.abc import Callable, Mapping
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

from liubovi.domain.language import Language

FORMS = 60_000
# Rarer words than these are all the same to whoever is learning.
MAX_RANK = 10_000


class FrequencyLists:
    """How common each word is, from the frequency lists of `wordfreq`.

    Forms count together as one word ("vado", "andare"), which is what `simplemma` is for.
    """

    def __init__(self) -> None:
        self._ranks: dict[Language, Mapping[str, int]] = {}
        self._lock = asyncio.Lock()

    async def ranks(self, language: Language) -> Mapping[str, int]:
        async with self._lock:  # A few seconds of work, once for each language.
            if language not in self._ranks:
                self._ranks[language] = await _apart(_rank, language)
            return self._ranks[language]


async def base_form(word: str, language: Language) -> str:
    """The word that a dictionary has for this form, or the form itself if it is not known."""
    return await _apart(_base_form, word, language)


async def _apart[T](work: Callable[..., T], *args: object) -> T:
    """In a process of its own: those libraries keep hundreds of megabytes loaded."""
    with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as pool:
        return await asyncio.get_running_loop().run_in_executor(pool, work, *args)


def _base_form(word: str, language: Language) -> str:
    import simplemma

    return simplemma.lemmatize(word, lang=language.value.split("-")[0])


def _rank(language: Language) -> dict[str, int]:
    import simplemma
    import wordfreq

    code = language.value.split("-")[0]
    weights: defaultdict[str, float] = defaultdict(float)
    lemmas = {}
    for form in wordfreq.top_n_list(code, FORMS):
        if form.isalpha():
            lemmas[form] = lemma = simplemma.lemmatize(form, lang=code).lower()
            weights[lemma] += wordfreq.word_frequency(form, code)
    common = sorted(weights, key=lambda lemma: weights[lemma], reverse=True)[:MAX_RANK]
    places = {lemma: place for place, lemma in enumerate(common, 1)}
    return {form: places[lemma] for form, lemma in lemmas.items() if lemma in places}
