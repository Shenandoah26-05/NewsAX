"""Fetches from every source and stores only what has not been seen before."""
from datetime import datetime, timedelta, timezone

from .db import save_if_new
from .sources import arxiv, blogs, openalex


def collect(config, db, extra_queries=()):
    """Returns (items found, items new, error messages). One failing source does not stop the rest."""
    sources = config["sources"]
    since = datetime.now(timezone.utc) - timedelta(days=sources["days"])
    documents, errors = [], []
    # any failure is recorded and skipped, so one source cannot cost the whole report
    for query in [*sources["arxiv_queries"], *extra_queries]:
        try:
            documents += arxiv.fetch(query, since)
        except Exception as e:
            errors.append(f"arXiv '{query}': {e}")
    for query in [*sources.get("openalex_queries", []), *extra_queries]:
        try:
            documents += openalex.fetch(query, since)
        except Exception as e:
            errors.append(f"OpenAlex '{query}': {e}")
    for feed in sources["blogs"]:
        try:
            documents += blogs.fetch("", since, [feed], errors=errors)
        except Exception as e:
            errors.append(f"{feed}: {e}")
    added = sum(save_if_new(db, d) for d in documents)
    return len(documents), added, errors
