"""Writes extra search phrases from your preferences, plus one that tries a new direction."""
import hashlib
import json
from datetime import date

from .llm import LLMError, ask_json
from .taste import reactions

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["queries", "explore"], "properties": {
    "queries": {"type": "array", "maxItems": 3, "items": {"type": "string", "maxLength": 60}},
    "explore": {"type": "string", "maxLength": 60}}}
SMALL_BUDGET = {"context": 4096, "output": 300}

PROMPT = """Write search phrases of 2 to 4 words for finding new research papers.
queries: up to 3 phrases for what this reader wants now. Avoid what they dislike.
explore: 1 phrase on a neighbouring subject that is not in the lists below.

Topics:
{topics}
What the reader has said:
{preferences}
Titles they liked:
{liked}
Titles they disliked:
{disliked}"""


def build_queries(config, db, topics, preferences, errors=None):
    """Extra queries for today. The model is asked once a day, or again when your feedback changes."""
    def titles(wanted):
        urls = dict.fromkeys(url for kind, url, _ in reactions(db) if kind in wanted)
        rows = (db.execute("SELECT title FROM articles WHERE url = ?", (u,)).fetchone() for u in urls)
        return [r[0] for r in rows if r][-8:]

    listed = lambda items: "\n".join(f"- {x}" for x in items) or "- nothing yet"
    prompt = PROMPT.format(topics=listed(topics), preferences=listed(preferences),
                           liked=listed(titles(("up", "more"))), disliked=listed(titles(("down", "stop"))))
    key = hashlib.sha256(json.dumps([date.today().isoformat(), config["llm"]["extraction"], prompt]).encode()).hexdigest()
    row = db.execute("SELECT queries FROM daily_queries WHERE key = ?", (key,)).fetchone()
    if row:
        return json.loads(row[0])

    llm = config["llm"]["extraction"]
    try:
        answer = ask_json(llm["provider"], llm["model"], prompt, SCHEMA, SMALL_BUDGET)
    except LLMError as e:  # the fixed queries still run
        if errors is not None:
            errors.append(f"Writing search phrases: {e}")
        return []
    own = answer["queries"] if isinstance(answer["queries"], list) else []
    own = own[:3] if preferences or titles(("up", "more", "down")) else []  # nothing to adapt to yet
    found = [" ".join(q.split()) for q in [*own, answer["explore"]] if isinstance(q, str) and q.strip()]
    found = list(dict.fromkeys(found))
    with db:
        db.execute("INSERT INTO daily_queries (key, queries) VALUES (?, ?)", (key, json.dumps(found)))
    return found
