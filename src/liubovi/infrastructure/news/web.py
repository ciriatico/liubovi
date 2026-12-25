"""News sites, read through their feeds."""

import asyncio
import codecs
import ipaddress
import re
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urljoin, urlsplit

import httpx2
import trafilatura
from lxml import etree
from lxml import html as lxml_html

from liubovi.application.ports import FoundArticle, FoundHeadline
from liubovi.domain.errors import InvalidInput, ProviderFailed
from liubovi.domain.news import Source

MAX_BYTES = 6_000_000
MAX_HEADLINES = 60
MAX_SUMMARY = 400
_FEED_TYPES = ("application/rss+xml", "application/atom+xml")


async def refuse_private_addresses(request: httpx2.Request) -> None:
    """Runs before every request, redirects included.

    Addresses come from the learner and from feeds: none may lead to this computer or its network.
    """
    try:
        found = await asyncio.get_running_loop().getaddrinfo(
            request.url.host, request.url.port or 443, type=socket.SOCK_STREAM
        )
    except (OSError, UnicodeError) as error:
        raise httpx2.ConnectError("The address does not exist.") from error
    if not all(ipaddress.ip_address(address[0]).is_global for *_, address in found):
        raise httpx2.ConnectError("The address is not on the internet.")


class WebNews:
    """`client` should refuse private addresses."""

    def __init__(self, client: httpx2.AsyncClient) -> None:
        self._client = client

    async def headlines(self, source: Source) -> list[FoundHeadline]:
        _, body, _ = await self._get(source.url)
        feed = _parse_feed(body)
        if feed is None:
            raise ProviderFailed("This address is no longer a news feed.")
        return _headlines(feed, source.url)

    async def find_source(self, address: str) -> Source:
        address = address if "://" in address else f"https://{address}"
        if not _is_web(address):
            raise InvalidInput("Type the address of a news site.")
        try:
            url, body, _ = await self._get(address)
            feed = _parse_feed(body)
            if feed is None and (link := await asyncio.to_thread(_linked_feed, body, url)):
                url, body, _ = await self._get(link)
                feed = _parse_feed(body)
        except ProviderFailed as error:
            raise InvalidInput(str(error)) from error
        if feed is None or not _headlines(feed, url):
            raise InvalidInput(
                "No news feed was found there. Try the address of the site's RSS page."
            )
        channel = next((e for e in feed.iter() if _name(e) == "channel"), feed)
        return Source((_child(channel, "title") or urlsplit(url).netloc)[:60], url)

    async def article(self, url: str, title: str) -> FoundArticle:
        final, body, charset = await self._get(url)
        page: bytes | str = body.decode(charset, "replace") if charset else body
        text = await asyncio.to_thread(
            trafilatura.extract,
            page,
            url=final,
            include_comments=False,
            include_tables=False,
            favor_precision=True,
        )
        image = await asyncio.to_thread(_cover, body, final)
        return FoundArticle(_paragraphs(text or "", title), image)

    async def _get(self, url: str) -> tuple[str, bytes, str | None]:
        """The final address, the content and its declared encoding."""
        try:
            async with self._stream(url) as response:
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        raise ProviderFailed("The page is too large.")
                return str(response.url), bytes(body), _known_charset(response.charset_encoding)
        except httpx2.HTTPStatusError as error:
            raise ProviderFailed(
                f"The site refused to answer ({error.response.status_code})."
            ) from error
        except (httpx2.HTTPError, httpx2.InvalidURL) as error:
            raise ProviderFailed("The site could not be reached.") from error

    @asynccontextmanager
    async def _stream(self, url: str) -> AsyncIterator[httpx2.Response]:
        request = self._client.build_request("GET", url)
        try:
            response = await self._client.send(request, stream=True, follow_redirects=True)
        except httpx2.ConnectError:  # Often gone a moment later.
            response = await self._client.send(request, stream=True, follow_redirects=True)
        try:
            yield response
        finally:
            await response.aclose()


def _known_charset(name: str | None) -> str | None:
    try:
        return codecs.lookup(name).name if name else None
    except LookupError:
        return None


def _is_web(url: str) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.netloc)


# --- Feeds: RSS and Atom ---


def _parse_feed(body: bytes) -> etree._Element | None:
    parser = etree.XMLParser(recover=True, resolve_entities=False, no_network=True, load_dtd=False)
    try:
        root = etree.fromstring(body.strip(), parser)
    except (etree.XMLSyntaxError, ValueError):
        return None
    return root if root is not None and _name(root) in ("rss", "feed", "RDF") else None


def _name(element: etree._Element) -> str:
    # Comments have a function for a tag.
    return etree.QName(element).localname if isinstance(element.tag, str) else ""


def _child(element: etree._Element, *names: str) -> str:
    for name in names:
        for child in element:
            # "media:title" is about a picture: only the feed's own elements count.
            if _name(child) == name and "mrss" not in (etree.QName(child).namespace or ""):
                return _plain("".join(child.itertext()))
    return ""


def _plain(text: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", unescape(text))).split())


def _headlines(feed: etree._Element, base: str) -> list[FoundHeadline]:
    now = datetime.now(UTC)
    found = []
    for item in (e for e in feed.iter() if _name(e) in ("item", "entry")):
        title = _child(item, "title")
        url = urljoin(base, _link(item))
        if not title or not _is_web(url):
            continue
        summary = _child(item, "description", "summary")
        published = _date(_child(item, "pubDate", "published", "date", "updated")) or now
        found.append(
            FoundHeadline(
                title=title,
                # Some repeat the title there.
                summary="" if summary.startswith(title) else _cut(summary),
                url=url,
                published_at=min(published, now),
                excerpt=_excerpt(item, title),
                image=_picture(item, url),
            )
        )
    found.sort(key=lambda h: h.published_at, reverse=True)
    return found[:MAX_HEADLINES]


def _excerpt(item: etree._Element, title: str) -> list[str]:
    """The text that some feeds carry along, as HTML: <content:encoded>."""
    raw = next((e for e in item if _name(e) == "encoded"), None)
    if raw is None:
        return []
    text = re.sub(r"</(p|h\d|li|div)>|<br[^>]*>", "\n", "".join(raw.itertext()))
    return _paragraphs("\n".join(_plain(line) for line in text.split("\n")), title)


def _picture(item: etree._Element, base: str) -> str:
    """The widest of the pictures declared, or else the first one in the text."""
    declared = []
    for element in item.iter():
        name, address = _name(element), element.get("url")
        kind = f"{element.get('type', '')} {element.get('medium', '')}"
        if address and (
            name == "thumbnail" or (name in ("content", "enclosure") and "image" in kind)
        ):
            width = element.get("width", "")
            declared.append((int(width) if width.isdigit() else 0, address))
    if declared:
        return _secure(max(declared, key=lambda d: d[0])[1], base)
    for element in item:
        if _name(element) in ("description", "summary", "content", "encoded"):
            html = unescape("".join(element.itertext()))
            if found := re.search(r"""<img[^>]*?\ssrc=["']([^"']+)""", html):
                return _secure(found[1], base)
    return ""


def _secure(address: str, base: str) -> str:
    """The browser goes straight there: only to the web, and never in the clear."""
    url = urljoin(base, unescape(address.strip()))
    return re.sub("^http:", "https:", url) if _is_web(url) else ""


def _link(item: etree._Element) -> str:
    links = [e for e in item if _name(e) == "link"]
    for link in links:  # Atom: <link rel="alternate" href="...">
        if link.get("href") and link.get("rel", "alternate") == "alternate":
            return link.get("href", "")
    return next((link.text.strip() for link in links if link.text and link.text.strip()), "")


def _date(text: str) -> datetime | None:
    for parse in (parsedate_to_datetime, datetime.fromisoformat):
        try:
            date = parse(text)
            return date if date.tzinfo else date.replace(tzinfo=UTC)
        except ValueError:
            continue
    return None


def _cut(text: str) -> str:
    return text if len(text) <= MAX_SUMMARY else text[:MAX_SUMMARY].rsplit(" ", 1)[0] + "…"


def _linked_feed(body: bytes, base: str) -> str | None:
    try:
        page = lxml_html.fromstring(body)
    except (etree.ParserError, etree.XMLSyntaxError, ValueError):
        return None
    for link in page.iter("link"):
        if link.get("type", "").lower() in _FEED_TYPES and link.get("href"):
            return urljoin(base, link.get("href"))
    return None


# --- Articles ---


def _cover(body: bytes, base: str) -> str:
    """The picture that the page offers to whoever links to it."""
    try:
        page = lxml_html.fromstring(body)
    except (etree.ParserError, etree.XMLSyntaxError, ValueError):
        return ""
    offered = {m.get("property") or m.get("name"): m.get("content") for m in page.iter("meta")}
    address = offered.get("og:image") or offered.get("twitter:image")
    return _secure(address, base) if address else ""


def _paragraphs(text: str, title: str) -> list[str]:
    lines = [" ".join(line.split()) for line in text.split("\n")]
    found = [
        line.removeprefix("- ")
        for line in lines
        # Two words are a button or a label ("- Published", "Czytaj więcej"), not a paragraph.
        if len(line.removeprefix("- ").split()) > 2 and line.casefold() != title.casefold()
    ]
    # Credits come before the text: "Author, BBC News", "Reading time: 2 min".
    start = next((i for i, line in enumerate(found) if not _is_credit(line)), 0)
    return found[start:]


def _is_credit(line: str) -> bool:
    return len(line) < 60 and not re.search(r"[.!?…:»”\"]$", line)
