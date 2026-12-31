"""Fetches from every source and stores only what has not been seen before."""
from datetime import datetime, timedelta, timezone

from .db import save_if_new
from .sources import arxiv, blogs


def collect(config, db):
    """Returns (items found, items new, error messages). One failing source does not stop the rest."""
    sources = config["sources"]
    since = datetime.now(timezone.utc) - timedelta(days=sources["days"])
    documents, errors = [], []
    for query in sources["arxiv_queries"]:
        try:
            documents += arxiv.fetch(query, since)
        except arxiv.SourceError as e:
            errors.append(f"arXiv '{query}': {e}")
    documents += blogs.fetch("", since, sources["blogs"], errors=errors)
    added = sum(save_if_new(db, d) for d in documents)
    return len(documents), added, errors
