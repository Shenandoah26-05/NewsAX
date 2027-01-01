"""Recent research from OpenAlex, a free index of papers. It stands in for Google Scholar."""
import json
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone

from . import Document

API_URL = "https://api.openalex.org/works"


def build_url(query, since, limit, today=None):
    filters = [f"to_publication_date:{(today or date.today()).isoformat()}", "has_abstract:true"]
    if since:
        filters.append(f"from_publication_date:{since.date().isoformat()}")
    params = {"search": query, "filter": ",".join(filters), "per-page": limit,
              "select": "id,doi,title,publication_date,abstract_inverted_index,primary_location"}
    # optional: a free key raises the daily allowance
    if os.environ.get("OPENALEX_API_KEY"):
        params["api_key"] = os.environ["OPENALEX_API_KEY"]
    return API_URL + "?" + urllib.parse.urlencode(params)


def abstract(index):
    """OpenAlex gives each word with its positions; this puts them back in order."""
    words = {position: word for word, positions in (index or {}).items() for position in positions}
    return " ".join(words[p] for p in sorted(words))


def parse(data):
    documents = []
    for work in data.get("results", []):
        link = (work.get("primary_location") or {}).get("landing_page_url") or work.get("doi") or work.get("id")
        title, text = work.get("title"), abstract(work.get("abstract_inverted_index"))
        if link and title and text and work.get("publication_date"):
            published = datetime.fromisoformat(work["publication_date"]).replace(tzinfo=timezone.utc)
            documents.append(Document(link, " ".join(title.split()), text, "openalex", published))
    return documents


def fetch(query, since=None, limit=15):
    request = urllib.request.Request(build_url(query, since, limit), headers={"User-Agent": "newsax/0.1"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return parse(json.load(response))
