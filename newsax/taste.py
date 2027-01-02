"""How your reactions change what gets picked. Old reactions fade."""
import json
from urllib.parse import urlsplit

from . import rank

WEIGHTS = {"up": 1.0, "more": 1.5, "down": -1.0}
HALF_LIFE_DAYS = 21  # a reaction counts half as much after three weeks
MEANING = 0.3        # most a topic can be pushed up or down
SOURCE = 0.02        # a smaller nudge for the website it came from
UNRELATED = 0.35     # similarity below this is treated as no connection
SAME_STORY = 0.8     # this close to a "stop showing" article counts as the same thing


def reactions(db):
    """(kind, article url, weight now) for every like, dislike and stop."""
    found = []
    rows = db.execute("SELECT f.kind, f.line_id, r.body, julianday('now') - julianday(f.created) "
                      "FROM feedback f JOIN reports r ON r.id = f.report_id WHERE f.kind != 'note'")
    for kind, line_id, body, age in rows:
        report = json.loads(body)
        lines = report["summary"] + report.get("links", []) + [x for s in report["sections"] for x in s["lines"]]
        facts = {f["id"]: f["url"] for f in report.get("facts", [])}
        ids = next((x["ids"] for x in lines if x["id"] == line_id), [])
        fade = 0.5 ** (max(age, 0) / HALF_LIFE_DAYS)
        found += [(kind, url, WEIGHTS.get(kind, 0) * fade) for url in {facts[i] for i in ids if i in facts}]
    return found


def _describe(db, url):
    row = db.execute("SELECT title, body FROM articles WHERE url = ?", (url,)).fetchone()
    return f"{row[0]}. {(row[1] or '')[:1000]}" if row else None


def adjust(config, db, items):
    """`items` are (url, vector). Returns {url: change in score}; None means do not show it at all."""
    past = [(kind, url, weight, _describe(db, url)) for kind, url, weight in reactions(db)]
    past = [p for p in past if p[3]]
    if not past or not items:
        return {url: 0.0 for url, _ in items}
    vectors = rank.embed(config["embeddings"]["model"], [p[3] for p in past])

    changes = {}
    for url, vector in items:
        close = [(rank.cosine(vector, v), p) for v, p in zip(vectors, past)]
        if any(p[0] == "stop" and (url == p[1] or s >= SAME_STORY) for s, p in close):
            changes[url] = None
            continue
        # the closest liked and closest disliked article decide, so many clicks on one story do not pile up
        pushes = [(s - UNRELATED) / (1 - UNRELATED) * p[2] for s, p in close if s > UNRELATED]
        meaning = max([x for x in pushes if x > 0], default=0) + min([x for x in pushes if x < 0], default=0)
        site = urlsplit(url).netloc
        source = sum(p[2] for p in past if urlsplit(p[1]).netloc == site)
        changes[url] = MEANING * max(-1, min(1, meaning)) + SOURCE * max(-2, min(2, source))
    return changes
