"""What the agent remembers: preferences from your notes, and past facts searchable by meaning."""
import json

from . import rank
from .llm import LLMError, ask_json

SCHEMA = {"type": "object", "properties": {"preference": {"type": "string", "maxLength": 200}},
          "required": ["preference"], "additionalProperties": False}
SMALL_BUDGET = {"context": 4096, "output": 300}

PROMPT = """A reader wrote a note on one line of their news report. Turn the note into one short sentence
about what they want to read, such as "Prefers practical tools over benchmarks."
Use only what the note says. If it says nothing about their taste, give an empty string.

The report line: {line}
The note: {note}"""


def _line_text(db, report_id, line_id):
    row = db.execute("SELECT body FROM reports WHERE id = ?", (report_id,)).fetchone()
    report = json.loads(row[0]) if row else {"summary": [], "sections": []}
    lines = report["summary"] + report.get("links", []) + [x for s in report["sections"] for x in s["lines"]]
    return next((x["text"] for x in lines if x["id"] == line_id), "")


def learn(config, db, errors=None):
    """Reads new notes and returns all preferences learned so far."""
    with db:  # a note that was changed or removed takes its preference with it
        db.execute("DELETE FROM preferences WHERE NOT EXISTS (SELECT 1 FROM feedback f "
                   "WHERE f.id = preferences.feedback_id AND f.note = preferences.note)")
    new = db.execute("SELECT id, report_id, line_id, note FROM feedback WHERE kind = 'note' "
                     "AND id NOT IN (SELECT feedback_id FROM preferences)").fetchall()
    llm = config["llm"]["extraction"]
    for feedback_id, report_id, line_id, note in new:
        prompt = PROMPT.format(line=_line_text(db, report_id, line_id), note=note)
        try:
            answer = ask_json(llm["provider"], llm["model"], prompt, SCHEMA, SMALL_BUDGET)
        except LLMError as e:  # tried again next time
            if errors is not None:
                errors.append(f"Learning from a note: {e}")
            continue
        with db:  # an empty answer is kept too, so the note is not read again
            db.execute("INSERT INTO preferences (feedback_id, note, text) VALUES (?, ?, ?)",
                       (feedback_id, note, str(answer["preference"]).strip()))
    return [text for text, in db.execute("SELECT text FROM preferences WHERE text != '' ORDER BY feedback_id")]


def index_facts(config, db):
    """Gives every new fact a vector, and forgets vectors of facts that are gone. Returns how many were added."""
    model = config["embeddings"]["model"]
    with db:
        # the fact text is compared too, because SQLite can give a new fact an old id
        db.execute("DELETE FROM fact_vectors WHERE NOT EXISTS (SELECT 1 FROM facts f "
                   "WHERE f.id = fact_vectors.fact_id AND f.text = fact_vectors.text AND fact_vectors.model = ?)", (model,))
    new = db.execute("SELECT id, text FROM facts WHERE id NOT IN (SELECT fact_id FROM fact_vectors)").fetchall()
    if not new:
        return 0
    vectors = rank.embed(model, [text for _, text in new])
    with db:
        db.executemany("INSERT INTO fact_vectors (fact_id, model, text, vector) VALUES (?, ?, ?, ?)",
                       [(i, model, text, json.dumps(v)) for (i, text), v in zip(new, vectors)])
    return len(new)


def search_facts(config, db, query, limit=5):
    """Past facts closest in meaning to `query`, best first, as (similarity, fact, title, url)."""
    index_facts(config, db)
    rows = db.execute("SELECT v.vector, f.text, a.title, a.url FROM fact_vectors v "
                      "JOIN facts f ON f.id = v.fact_id JOIN articles a ON a.id = f.article_id").fetchall()
    if not rows:
        return []
    wanted = rank.embed(config["embeddings"]["model"], [query])[0]
    scored = sorted(((rank.cosine(wanted, json.loads(v)), text, title, url) for v, text, title, url in rows), reverse=True)
    return scored[:limit]
