"""Recent papers from the official arXiv API."""
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

from . import Document

API_URL = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
DELAY = 3  # arXiv asks for no more than one request every 3 seconds
_last_request = None


class SourceError(Exception):
    pass


def build_url(query, limit):
    phrase = query.replace('"', " ").strip()
    return API_URL + "?" + urllib.parse.urlencode({
        "search_query": f'all:"{phrase}"', "sortBy": "submittedDate",
        "sortOrder": "descending", "max_results": limit})


def _download(url):
    global _last_request
    if _last_request is not None:
        time.sleep(max(0, DELAY - (time.monotonic() - _last_request)))
    request = urllib.request.Request(url, headers={"User-Agent": "newsax/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read()
    except OSError as e:
        raise SourceError(f"arXiv request failed: {e}")
    finally:
        _last_request = time.monotonic()


def parse(xml):
    try:
        feed = ET.fromstring(xml)
    except ET.ParseError as e:
        raise SourceError(f"arXiv sent a reply that is not valid XML: {e}")
    documents = []
    for entry in feed.findall(ATOM + "entry"):
        field = lambda name: " ".join(entry.findtext(ATOM + name, "").split())
        if "/api/errors" in field("id"):
            raise SourceError(f"arXiv error: {field('summary')}")
        documents.append(Document(
            url=re.sub(r"v\d+$", "", field("id")),  # a revised paper keeps the same link
            title=field("title"), text=field("summary"), source="arxiv",
            published=datetime.fromisoformat(field("published").replace("Z", "+00:00"))))
    return documents


def fetch(query, since=None, limit=50):
    """Newest first. `since` is a timezone-aware datetime; older papers are left out."""
    documents = parse(_download(build_url(query, limit)))
    return [d for d in documents if since is None or d.published >= since]
