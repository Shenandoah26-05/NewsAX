"""First rough filter: how close is each article to the topics in profile.yaml?"""
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from .llm import LLMError, post

PROFILE = Path(__file__).resolve().parent.parent / "profile.yaml"
EMBED_URL = "http://localhost:11434/api/embed"
BOOST = 0.05
BATCH = 32


def load_profile(path=PROFILE):
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        profile = {k: [str(v) for v in data.get(k) or []] for k in ("topics", "publications", "avoid", "style")}
    except (OSError, yaml.YAMLError, AttributeError, TypeError) as e:
        raise LLMError(f"Could not read {path}: {e}")
    if not profile["topics"]:
        raise LLMError(f"Add at least one topic to {path}")
    return profile


def embed(model, texts):
    """One vector per text, from Ollama. Long texts are cut to what the model can read."""
    vectors = []
    for start in range(0, len(texts), BATCH):
        reply = post(EMBED_URL, {"model": model, "input": texts[start:start + BATCH], "truncate": True})
        vectors += reply.get("embeddings", [])
    if len(vectors) != len(texts):
        raise LLMError("Ollama did not return one embedding per text.")
    return vectors


def cosine(a, b):
    size = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / size if size else 0.0


def _mentions(text, phrases):
    return any(re.search(rf"\b{re.escape(p)}\b", text, re.IGNORECASE) for p in phrases)


def rank(config, db, profile):
    """Scores recent articles, saves the scores and returns the best as (score, title, url)."""
    since = (datetime.now(timezone.utc) - timedelta(days=config["sources"]["days"])).isoformat()
    rows = db.execute("SELECT id, title, url, body, source FROM articles WHERE published >= ?", (since,)).fetchall()
    from .history import reported_urls  # imported here because history uses this module
    shown = reported_urls(db)
    rows_kept = [r for r in rows if r[2] not in shown and not _mentions(f"{r[1]} {r[3]}", profile["avoid"])]
    with db:  # scores from an earlier profile must not linger
        db.execute("UPDATE articles SET score = NULL")
    if not rows_kept:
        return []

    model = config["embeddings"]["model"]
    topics = embed(model, profile["topics"])
    # title and opening lines are enough to tell what an article is about
    articles = embed(model, [f"{title}. {(body or '')[:1000]}" for _, title, _, body, _ in rows_kept])

    from .taste import adjust  # imported here because taste uses this module
    changes = adjust(config, db, [(r[2], v) for r, v in zip(rows_kept, articles)])

    scored = []
    for (article_id, title, url, _, _), vector in zip(rows_kept, articles):
        if changes[url] is None:  # you asked to stop seeing this
            continue
        score = max(cosine(vector, t) for t in topics) + changes[url]
        if any(p.lower() in url.lower() for p in profile["publications"]):
            score += BOOST
        scored.append((score, article_id, title, url))
    scored.sort(reverse=True)
    with db:
        db.executemany("UPDATE articles SET score = ? WHERE id = ?", [(s, i) for s, i, _, _ in scored])
    best = scored[:config["ranking"]["candidates"]]
    # papers far outnumber posts, so also pass on the closest posts for each reserved blog place
    blog_ids = {r[0] for r in rows_kept if r[4] == "blog"}
    spare = 3 * config["ranking"].get("blog_slots", 0)
    closest_posts = [x for x in scored if x[1] in blog_ids][:spare]
    best += [x for x in closest_posts if x not in best]
    return [(s, title, url) for s, _, title, url in best]
