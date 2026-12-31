"""New posts from blog RSS/Atom feeds, with menus and ads stripped from the page."""
import calendar
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlsplit

import feedparser
import trafilatura

from . import Document

MAX_BYTES = 5_000_000


def _download(url):
    # links come from outside, so only web addresses are opened (never file:// and the like)
    if urlsplit(url).scheme not in ("http", "https"):
        raise ValueError(f"Not a web address: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "newsax/0.1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read(MAX_BYTES)


def clean(html):
    """The readable text of a page or HTML fragment, or an empty string."""
    return trafilatura.extract(html, include_comments=False) or ""


def _published(entry):
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    return datetime.fromtimestamp(calendar.timegm(parsed), timezone.utc) if parsed else None


def _text(entry):
    try:
        text = clean(_download(entry["link"]))
    except (OSError, ValueError):
        text = ""
    if text:
        return text
    # fall back to what the feed itself carries
    html = entry["content"][0]["value"] if entry.get("content") else entry.get("summary", "")
    return clean(f"<html><body><article>{html}</article></body></html>")


def fetch(query, since=None, feeds=(), limit=10, errors=None):
    """Up to `limit` recent posts per feed. An empty query keeps everything.

    A feed that fails is skipped; its message is added to `errors` if a list is given.
    """
    words = query.lower().split()
    documents = []
    for feed_url in feeds:
        try:
            feed = feedparser.parse(_download(feed_url))
            if not feed.entries:
                raise ValueError("no posts found")
        except (OSError, ValueError) as e:
            if errors is not None:
                errors.append(f"{feed_url}: {e}")
            continue
        for entry in feed.entries[:limit]:
            published = _published(entry)
            if not entry.get("link") or not published or (since and published < since):
                continue
            title, text = entry.get("title", ""), _text(entry)
            if text and all(w in f"{title} {text}".lower() for w in words):
                documents.append(Document(entry["link"], title, text, "blog", published))
    return documents
