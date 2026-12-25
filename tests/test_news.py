from dataclasses import replace

import httpx2
import pytest

from liubovi.application.news import MAX_PICKS, MAX_SHOWN
from liubovi.domain.errors import InvalidInput, NotFound, ProviderFailed
from liubovi.domain.language import Language, Level
from liubovi.domain.news import Editor, Source
from liubovi.infrastructure.news.web import WebNews, refuse_private_addresses

RU = Language.RUSSIAN
A, B = Source("A", "https://a.example/rss"), Source("B", "https://b.example/rss")


@pytest.fixture
async def service(russian, news):
    await russian.news.save_editor(Editor(likes="chess", avoids="football", sources={RU: [B, A]}))
    news.titles = {A.url: ["a1", "a2", "a3"], B.url: ["b1"]}
    return russian.news


def picks(*numbers):
    return {"picks": [{"number": n, "reason": f"because {n}"} for n in numbers]}


def when_choosing(model):
    """The last time the editor was asked to choose. It is asked to rate them after that."""
    return next(p for p in reversed(model.prompts) if "- picks:" in p.system)


def titles(headlines):
    return [h.title for h in headlines]


async def test_the_editor_reads_the_headlines_of_every_source(service, model):
    model.json = picks(2, 99, 1, 2)
    page = await service.refresh(RU)
    prompt = when_choosing(model)
    assert "chess" in prompt.system and "football" in prompt.system
    # Newest first, in turns, so that no source takes every place.
    assert prompt.turns[0].text.splitlines()[:2] == ["1. a3 (A)", "2. b1 (B)"]
    # The number that is not on the list is left out, and so is the repeated one.
    assert [(h.title, h.reason) for h in page.picks] == [("b1", "because 2"), ("a3", "because 1")]
    assert titles(page.others) == ["a2", "a1"]
    assert await service.page(RU) == page


async def test_picks_have_the_picture_of_their_page(service, model, news):
    news.articles = {"https://news.example/a3": ["Text."]}
    model.json = picks(1)
    page = await service.refresh(RU)
    assert page.picks[0].image == "https://news.example/a3.jpg"
    # Its text is known: the page is not asked for again.
    news.fetched.clear()
    assert (await service.refresh(RU)).picks == page.picks
    assert "https://news.example/a3" not in news.fetched


async def test_a_refresh_leaves_only_what_the_sites_have_now(service, model, news):
    model.json = picks(1)
    [old] = (await service.refresh(RU)).picks
    news.titles = {A.url: ["a4"], B.url: ["b1"]}
    page = await service.refresh(RU)
    assert (titles(page.picks), titles(page.others)) == (["a4"], ["b1"])
    with pytest.raises(NotFound):
        await service.open(old.id)
    news.titles = {}  # Nobody answers: better the ones of before than none.
    after = await service.refresh(RU)
    assert (after.picks, after.silent_sources) == (page.picks, ["B", "A"])


async def test_not_too_many(service, news, model):
    news.titles = {A.url: [f"a{n}" for n in range(30)], B.url: [f"b{n}" for n in range(30)]}
    model.json = picks(*range(1, 31))
    page = await service.refresh(RU)
    assert (len(page.picks), len(page.others)) == (MAX_PICKS, MAX_SHOWN - MAX_PICKS)


async def test_what_was_read_is_remembered_without_the_news(service, model, news, clock):
    model.json = picks(1)
    [headline] = (await service.refresh(RU)).picks
    await service.open(headline.id)
    page = await service.refresh(RU)
    # Still there, as read, but the editor does not choose it again.
    assert "a3 " not in when_choosing(model).turns[0].text
    assert [h.title for h in page.others if h.read_at] == ["a3"]
    everything = news.titles
    news.titles = {B.url: ["b1"]}
    assert "a3" not in titles((await service.refresh(RU)).others)
    news.titles = everything
    assert [h.title for h in (await service.refresh(RU)).others if h.read_at] == ["a3"]


async def test_news_for_the_level_of_the_learner_comes_first(service, russian, model, news):
    news.articles["https://news.example/a3"] = [" ".join(["odd"] * 30) + "."] * 4
    news.articles["https://news.example/b1"] = ["Common common common common common."] * 20
    model.json = picks(1, 2)
    profile = await russian.community.profile()
    for level, expected in (("A1", ["b1", "a3"]), ("C1", ["a3", "b1"])):
        await russian.community.save_profile(replace(profile, levels={RU: Level(level)}))
        assert titles((await service.refresh(RU)).picks) == expected


async def test_without_a_model_the_headlines_are_still_there(service, model):
    model.failing = True
    page = await service.refresh(RU)
    assert (page.editor_problem, page.picks, len(page.others)) == ("down", [], 4)
    model.failing, model.json = False, picks(1)
    assert len((await service.refresh(RU)).picks) == 1


async def test_a_source_that_is_down_does_not_stop_the_others(service, model, news):
    del news.titles[A.url]
    model.json = picks(1)
    page = await service.refresh(RU)
    assert (page.silent_sources, titles(page.picks)) == (["A"], ["b1"])


async def test_sources_are_suggested_until_the_learner_chooses(russian):
    editor = await russian.news.editor()
    assert set(editor.sources) == set(Language) and all(editor.sources.values())
    await russian.news.save_editor(replace(editor, sources=editor.sources | {RU: [A]}))
    assert (await russian.news.editor()).sources[RU] == [A]


async def test_reading_an_article(service, model, news):
    model.json = picks(1)
    [headline] = (await service.refresh(RU)).picks
    news.fetched.clear()
    article = await service.open(headline.id)
    assert article.paragraphs == []  # The site refused. It is asked again next time.
    news.articles[headline.url] = ["один", "два"]
    assert (await service.open(headline.id)).paragraphs == ["один", "два"]
    await service.open(headline.id)
    assert len(news.fetched) == 2
    assert (await service.page(RU)).picks[0].read_at
    with pytest.raises(NotFound):
        await service.open("nope")


async def test_the_picks_say_how_hard_they_are(service, model, news):
    news.articles["https://news.example/a3"] = ["Common common common common common."] * 20
    news.articles["https://news.example/b1"] = [" ".join(["odd"] * 30) + "."] * 4
    news.excerpts["a2"] = ["Common common common common."] * 20
    model.json = picks(1, 2, 3, 4)
    page = await service.refresh(RU)
    found = {h.title: h.difficulty for h in page.picks}
    assert found == {"a3": "easy", "b1": "hard", "a2": "easy", "a1": None}
    # The site refused this one, but its feed has a part of it.
    article = await service.open(page.picks[2].id)
    assert (article.whole, len(article.paragraphs)) == (False, 20)


async def test_a_word_opened_in_the_news_remembers_where(service, russian, model):
    model.json = picks(1)
    [headline] = (await service.refresh(RU)).picks
    model.json = {}
    await russian.dictionary.open_in_news(headline.id, "идти")
    [word] = await russian.review.opened_words()
    assert (word.headline.title, word.message, word.headword) == ("a3", None, "идти́")


# --- The adapter ---

RSS = """
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel><title>Site &amp; co</title>
<item><media:title>A picture</media:title><title><![CDATA[Zażółć <b>gęślą</b> &amp; jaźń]]></title>
<link>https://site.example/1</link><description>&lt;img src="x"&gt;Two&nbsp;words</description>
<pubDate>Thu, 24 Dec 2020 10:00:00 +0100</pubDate>
<c:encoded xmlns:c="http://purl.org/rss/1.0/modules/content/"><![CDATA[<p>First of <b>two</b> parts.</p><p>More</p><p>The second one.</p>]]></c:encoded></item>
<item><title>Script</title><link>javascript:alert(1)</link></item>
<item><title>Future</title><link>/2</link><pubDate>Thu, 24 Dec 2099 10:00:00 GMT</pubDate></item>
</channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><title>Atom</title><entry><title>One</title>
<link rel="self" href="https://x.example/no"/><link href="https://x.example/yes"/>
<published>2020-01-01T00:00:00Z</published></entry></feed>"""
PAGE = '<html><head><link rel="alternate" type="application/rss+xml" href="/rss"></head></html>'
TEXT = "<p>" + "</p><p>".join(f"This is the paragraph number {n} of the story." for n in range(9))


def web(**pages):
    def serve(request):
        name = request.url.path.strip("/") or "home"
        return httpx2.Response(200, content=pages[name]) if name in pages else httpx2.Response(403)

    return WebNews(httpx2.AsyncClient(transport=httpx2.MockTransport(serve)))


async def test_rss_in_an_old_encoding():
    xml = '<?xml version="1.0" encoding="ISO-8859-2"?>' + RSS
    found = await web(rss=xml.encode("iso-8859-2")).headlines(
        Source("", "https://site.example/rss")
    )
    future, story = found
    assert (story.title, story.summary) == ("Zażółć gęślą & jaźń", "Two words")
    assert story.image == "https://site.example/x"
    assert story.excerpt == ["First of two parts.", "The second one."]
    assert story.published_at.isoformat() == "2020-12-24T10:00:00+01:00"
    assert (future.url, future.published_at.year < 2099) == ("https://site.example/2", True)


async def test_atom():
    [story] = await web(rss=ATOM.encode()).headlines(Source("", "https://x.example/rss"))
    assert (story.title, story.url) == ("One", "https://x.example/yes")


async def test_a_site_leads_to_its_feed():
    site = web(home=PAGE.encode(), rss=RSS.encode())
    assert await site.find_source("site.example") == Source("Site & co", "https://site.example/rss")
    for address in ("site.example/nothing", "ftp://site.example", "http://"):
        with pytest.raises(InvalidInput):
            await site.find_source(address)
    with pytest.raises(InvalidInput):
        await web(home=b"<html></html>").find_source("site.example")


async def test_the_widest_picture_of_a_feed():
    pictures = """<m:group xmlns:m="http://search.yahoo.com/mrss/">
        <m:content url="https://p.example/film.mp4" type="video/mp4" width="1920"/>
        <m:thumbnail url="https://p.example/small.jpg" width="90"/>
        <m:content url="http://p.example/large.jpg" medium="image" width="900"/></m:group>"""
    xml = RSS.replace("<title>Future", f"{pictures}<title>Future")
    future, _ = await web(rss=xml.encode()).headlines(Source("", "https://site.example/rss"))
    assert future.image == "https://p.example/large.jpg"


async def test_the_text_of_an_article():
    html = (
        f"<html><body><article><h1>The story</h1><p>- Published</p>"
        f"<p>Author of the story, Some News</p>{TEXT}</article></body></html>"
    )
    html = f'<meta property="og:image" content="/big.jpg?a=1&amp;b=2">{html}'
    article = await web(story=html.encode()).article("https://site.example/story", "The story")
    paragraphs = article.paragraphs
    assert article.image == "https://site.example/big.jpg?a=1&b=2"
    assert paragraphs[0] == "This is the paragraph number 0 of the story."
    assert len(paragraphs) == 9
    with pytest.raises(ProviderFailed):
        await web().article("https://site.example/story", "")


@pytest.mark.parametrize(
    "host", ["127.0.0.1", "localhost", "192.168.0.1", "[::1]", "169.254.169.254"]
)
async def test_addresses_of_the_local_network_are_refused(host):
    hooks = {"request": [refuse_private_addresses]}
    transport = httpx2.MockTransport(lambda _: httpx2.Response(200, content=RSS.encode()))
    site = WebNews(httpx2.AsyncClient(transport=transport, event_hooks=hooks))
    with pytest.raises(InvalidInput):
        await site.find_source(f"http://{host}/rss")


async def test_headlines_are_rated_by_interest(service, model):
    model.json = picks(1) | {
        "ratings": [
            {"number": 1, "interest": 9},
            {"number": 2, "interest": -3},
            {"number": 3, "interest": 70},
            {"number": 99, "interest": 5},
        ]
    }
    page = await service.refresh(RU)
    asked = model.prompts[-1]
    assert "chess" in asked.system and "football" in asked.system
    # Only what is on the screen is rated. Numbers off the scale or off the list do no harm.
    assert len(asked.turns[0].text.splitlines()) == 4
    in_order = [line.split()[1] for line in asked.turns[0].text.splitlines()]
    interest = {h.title: h.interest for h in page.picks + page.others}
    assert [interest[title] for title in in_order] == [9, 0, 10, None]
    assert await service.page(RU) == page


async def test_without_ratings_the_news_is_still_there(service, model):
    model.json = picks(1)
    page = await service.refresh(RU)
    assert page.picks and not page.editor_problem
    assert {h.interest for h in page.picks + page.others} == {None}


async def test_nothing_to_rate_by(service, russian, model):
    await russian.news.save_editor(Editor(sources={RU: [B, A]}))
    model.json = picks(1)
    before = len(model.prompts)
    await service.refresh(RU)
    assert len(model.prompts) == before + 1
