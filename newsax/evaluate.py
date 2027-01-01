"""Compares the ranking with the read/skip marks in labels.csv."""
import csv

from .db import ROOT, normalize_url
from .llm import LLMError
from .rank import cosine, embed
from .score import cached_score


def evaluate(config, db, profile, path=ROOT / "labels.csv"):
    """Returns (number marked read, hits for similarity, hits for the model)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        labels = {normalize_url(r["url"]): r["label"].strip().lower() for r in csv.DictReader(f)}
    rows = []
    for url, label in labels.items():
        article = db.execute("SELECT title, body FROM articles WHERE url = ?", (url,)).fetchone()
        if article and label in ("read", "skip"):
            rows.append((label == "read", url, *article))
    wanted = sum(r[0] for r in rows)
    if not wanted:
        raise LLMError("No labelled articles marked 'read' are in the database. Run collect first.")

    model = config["embeddings"]["model"]
    topics = embed(model, profile["topics"])
    vectors = embed(model, [f"{title}. {(body or '')[:1000]}" for _, _, title, body in rows])
    similarity = [max(cosine(v, t) for t in topics) for v in vectors]
    scores = [cached_score(db, config["llm"]["scoring"], profile["topics"], url, title, body)["total"]
              for _, url, title, body in rows]

    def hits(keys):
        best = sorted(range(len(rows)), key=keys.__getitem__, reverse=True)[:wanted]
        return sum(rows[i][0] for i in best)

    return wanted, hits(similarity), hits(list(zip(scores, similarity)))
