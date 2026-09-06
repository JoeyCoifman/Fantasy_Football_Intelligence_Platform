"""Current NFL news fetch and AI digest service."""

from __future__ import annotations

import html
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from defusedxml import ElementTree as ET

from sqlalchemy.orm import Session

from app.config import settings
from app.url_security import validated_http_url
from schemas.news import NewsDigestResponse, NewsItem
from services.ai_advisor import AIAdvisorService


logger = logging.getLogger(__name__)

MAX_NEWS_ITEMS = 8
NEWS_FETCH_TIMEOUT_SECONDS = 8
MAX_FEED_BYTES = 2_000_000

_NEWS_CACHE: tuple[float, NewsDigestResponse] | None = None


@dataclass(frozen=True)
class ParsedFeedItem:
    """Internal representation used before response validation."""

    title: str
    link: str
    source: str
    published_at: str | None
    summary: str | None
    published_sort: datetime | None


def get_news_digest(
    database: Session,
) -> NewsDigestResponse:
    """Return cached current news plus optional AI digest."""

    cached = _get_cached_response()
    if cached is not None:
        return cached

    items = fetch_news_items()
    ai_digest = None
    ai_status = "unavailable"

    if items:
        try:
            service = AIAdvisorService(database)
            ai_digest = service.news_digest(
                news_items=[
                    {
                        "title": item.title,
                        "source": item.source,
                        "published_at": item.published_at,
                        "summary": item.summary,
                        "link": item.link,
                    }
                    for item in items
                ],
            )
            ai_status = "available"
        except Exception as exc:  # pragma: no cover - provider availability is environment-dependent.
            logger.warning(
                "News AI digest unavailable: %s",
                exc,
            )

    response = NewsDigestResponse(
        items=[
            NewsItem(
                title=item.title,
                link=item.link,
                source=item.source,
                published_at=item.published_at,
                summary=item.summary,
            )
            for item in items
        ],
        ai_digest=ai_digest,
        ai_status=ai_status,
        fetched_at=datetime.now(timezone.utc),
        cache_ttl_seconds=(
            settings.FANTASY_IQ_NEWS_CACHE_TTL_SECONDS
        ),
    )

    _set_cached_response(response)
    return response


def fetch_news_items() -> list[ParsedFeedItem]:
    """Fetch configured RSS/Atom feeds and return recent unique items."""

    items: list[ParsedFeedItem] = []

    for feed_url in get_feed_urls():
        try:
            items.extend(parse_feed(feed_url))
        except Exception as exc:  # pragma: no cover - network failures vary.
            logger.warning(
                "News feed unavailable %s: %s",
                feed_url,
                exc,
            )

    deduped: dict[str, ParsedFeedItem] = {}
    for item in items:
        key = item.link or item.title.lower()
        if key and key not in deduped:
            deduped[key] = item

    return sorted(
        deduped.values(),
        key=lambda item: (
            item.published_sort is not None,
            item.published_sort or datetime.min.replace(tzinfo=timezone.utc),
        ),
        reverse=True,
    )[:MAX_NEWS_ITEMS]


def get_feed_urls() -> list[str]:
    """Parse configured feed URLs."""

    return [
        feed_url.strip()
        for feed_url in settings.FANTASY_IQ_NEWS_FEEDS.split(",")
        if feed_url.strip()
    ]


def parse_feed(feed_url: str) -> list[ParsedFeedItem]:
    """Download and parse a single RSS or Atom feed."""

    feed_url = validated_http_url(feed_url, require_https=True)

    request = Request(
        feed_url,
        headers={
            "User-Agent": "FantasyIQ/1.0 (+local app)",
        },
    )

    with urlopen(  # nosec B310 - validated_http_url restricts this to HTTPS.
        request,
        timeout=NEWS_FETCH_TIMEOUT_SECONDS,
    ) as response:
        raw_xml = response.read(MAX_FEED_BYTES + 1)
    if len(raw_xml) > MAX_FEED_BYTES:
        raise ValueError("News feed exceeded the maximum response size.")

    root = ET.fromstring(raw_xml)
    channel = root.find("channel")
    source = (
        clean_text(
            find_child_text(channel, "title")
            if channel is not None
            else find_namespaced_text(root, "title")
        )
        or feed_url
    )

    parsed_items: list[ParsedFeedItem] = []

    for item in root.findall(".//item"):
        parsed = parse_rss_item(item, source)
        if parsed is not None:
            parsed_items.append(parsed)

    if parsed_items:
        return parsed_items

    for entry in root.findall(".//{*}entry"):
        parsed = parse_atom_entry(entry, source)
        if parsed is not None:
            parsed_items.append(parsed)

    return parsed_items


def parse_rss_item(
    item: ET.Element,
    source: str,
) -> ParsedFeedItem | None:
    """Parse one RSS item."""

    title = clean_text(find_child_text(item, "title"))
    link = clean_text(find_child_text(item, "link"))

    if not title or not link:
        return None

    published_raw = clean_text(
        find_child_text(item, "pubDate")
        or find_child_text(item, "published")
        or find_child_text(item, "updated")
    )
    published_at, published_sort = normalize_published_at(
        published_raw
    )

    return ParsedFeedItem(
        title=title,
        link=link,
        source=source,
        published_at=published_at,
        summary=clean_text(
            find_child_text(item, "description")
        ),
        published_sort=published_sort,
    )


def parse_atom_entry(
    entry: ET.Element,
    source: str,
) -> ParsedFeedItem | None:
    """Parse one Atom entry."""

    title = clean_text(
        find_namespaced_text(entry, "title")
    )
    link = ""
    for candidate in entry.findall("{*}link"):
        href = candidate.attrib.get("href")
        if href:
            link = href
            break

    if not title or not link:
        return None

    published_raw = clean_text(
        find_namespaced_text(entry, "published")
        or find_namespaced_text(entry, "updated")
    )
    published_at, published_sort = normalize_published_at(
        published_raw
    )

    return ParsedFeedItem(
        title=title,
        link=link,
        source=source,
        published_at=published_at,
        summary=clean_text(
            find_namespaced_text(entry, "summary")
        ),
        published_sort=published_sort,
    )


def find_child_text(
    element: ET.Element | None,
    tag: str,
) -> str | None:
    """Find direct child text without namespace handling."""

    if element is None:
        return None

    child = element.find(tag)
    return child.text if child is not None else None


def find_namespaced_text(
    element: ET.Element | None,
    tag: str,
) -> str | None:
    """Find text for a tag that may use an XML namespace."""

    if element is None:
        return None

    child = element.find(f"{{*}}{tag}")
    return child.text if child is not None else None


def clean_text(value: str | None) -> str:
    """Strip feed HTML and normalize whitespace."""

    if not value:
        return ""

    without_tags = re.sub(
        r"<[^>]+>",
        " ",
        html.unescape(value),
    )
    return re.sub(
        r"\s+",
        " ",
        without_tags,
    ).strip()


def normalize_published_at(
    value: str,
) -> tuple[str | None, datetime | None]:
    """Return display and sort timestamps from feed text."""

    if not value:
        return None, None

    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.isoformat(), parsed
    except (TypeError, ValueError, IndexError, URLError):
        return value, None


def _get_cached_response() -> NewsDigestResponse | None:
    if _NEWS_CACHE is None:
        return None

    created_at, response = _NEWS_CACHE
    if (
        time.time() - created_at
        > settings.FANTASY_IQ_NEWS_CACHE_TTL_SECONDS
    ):
        return None

    return response


def _set_cached_response(
    response: NewsDigestResponse,
) -> None:
    global _NEWS_CACHE
    _NEWS_CACHE = (time.time(), response)
