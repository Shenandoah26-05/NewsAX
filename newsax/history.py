"""What earlier days' reports showed, and how today's news relates to it."""
import json

from . import rank

DAYS = 30  # how far back links can point
MOST = 3


def earlier_reports(db):
    """(date, report) for reports saved before today, newest first."""
    rows = db.execute("SELECT date(created, 'localtime') AS day, body FROM reports "
                      "WHERE day < date('now', 'localtime') AND day >= date('now', 'localtime', ?) ORDER BY id DESC",
                      (f"-{DAYS} days",))
    return [(day, json.loads(body)) for day, body in rows]


def reported_urls(db):
    """Links of articles already shown on an earlier day."""
    return {article[2] for _, report in earlier_reports(db) for article in report.get("articles", [])}


def find_links(config, db, facts, articles):
    """Pairs today's facts with the closest fact from an earlier report, best pairs first.

    The text comes straight from saved facts, so a link can never be made up.
    """
    today_urls = {a[2] for a in articles}
    past = {}
    for day, report in earlier_reports(db):
        for fact in report.get("facts", []):
            if fact["url"] not in today_urls:
                past.setdefault((fact["url"], fact["fact"]), {**fact, "date": day})
    past = list(past.values())
    if not facts or not past:
        return []

    model = config["embeddings"]["model"]
    vectors = rank.embed(model, [f["fact"] for f in facts] + [f["fact"] for f in past])
    pairs = sorted(((rank.cosine(vectors[i], vectors[len(facts) + j]), i, j)
                    for i in range(len(facts)) for j in range(len(past))), reverse=True)
    links, used = [], set()
    for similarity, i, j in pairs:
        if similarity < config["memory"]["link_similarity"] or len(links) == MOST:
            break
        now, before = facts[i], past[j]
        if now["url"] in used or before["url"] in used:  # one link for each article
            continue
        used |= {now["url"], before["url"]}
        links.append({"id": f"R{len(links) + 1}", "text": now["fact"], "ids": [now["id"]],
                      "earlier": {k: before[k] for k in ("fact", "url", "title", "date")}})
    return links
