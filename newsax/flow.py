"""The daily run: collect, rank, score, read for facts, then write the report.

Progress is saved after each step, so a run that fails continues from that step next time.
"""
import json
from datetime import date
from pathlib import Path
import sqlite3

from .collect import collect
from .db import ROOT, connect
from .facts import facts_for
from .history import find_links
from .llm import LLMError
from .memory import index_facts, learn
from .rank import load_profile, rank
from .report import render
from .score import score
from .synthesize import synthesize


def steps(config):
    """(name, function) pairs in order. Each takes the state so far and returns what it adds."""
    def with_db(work):
        db = connect(config["paths"]["database"])
        try:
            return work(db)
        finally:
            db.close()

    def collect_step(state):
        return {"errors": with_db(lambda db: collect(config, db))[2]}

    def rank_step(state):
        return {"candidates": with_db(lambda db: rank(config, db, load_profile()))}

    def score_step(state):
        errors = list(state["errors"])
        best = with_db(lambda db: score(config, db, load_profile(), state["candidates"], errors))
        return {"best": best, "errors": errors}

    def learn_step(state):
        errors = list(state["errors"])
        with_db(lambda db: learn(config, db, errors))
        return {"errors": errors}

    def remember_step(state):
        errors = list(state["errors"])
        try:
            with_db(lambda db: index_facts(config, db))
        except LLMError as e:  # the report matters more than the search index
            errors.append(f"Saving facts for search: {e}")
        return {"errors": errors}

    def facts_step(state):
        errors = list(state["errors"])

        def read(db):
            found = []
            for number, (_, title, url, _) in enumerate(state["best"], 1):
                print(f"Reading {number}/{len(state['best'])}: {title}", flush=True)
                try:
                    found += facts_for(config, db, url)
                except LLMError as e:
                    errors.append(f"Reading '{title}': {e}")
            return found

        return {"facts": with_db(read), "errors": errors}

    def synthesize_step(state):
        print("Writing the report", flush=True)
        return {"written": synthesize(config, state["facts"], load_profile()["style"])}

    def link_step(state):
        errors = list(state["errors"])
        try:
            links = with_db(lambda db: find_links(config, db, state["facts"], state["best"]))
        except LLMError as e:
            errors.append(f"Linking to earlier reports: {e}")
            links = []
        return {"written": {**state["written"], "links": links}, "errors": errors}

    def report_step(state):
        def save(db):  # kept with its line ids, for the web page and feedback
            saved = {**state["written"], "facts": state["facts"], "articles": state["best"]}
            with db:
                db.execute("INSERT INTO reports (body) VALUES (?)", (json.dumps(saved),))

        today = date.today().isoformat()
        folder = ROOT / config["paths"]["reports"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"report-{today}.md"
        text = render(state["written"], state["facts"], state["best"], today, state["errors"])
        path.write_text(text, encoding="utf-8")
        with_db(save)
        return {"report": str(path)}

    return [("collect", collect_step), ("rank", rank_step), ("score", score_step), ("learn", learn_step), ("read_facts", facts_step),
            ("remember", remember_step),
            ("synthesize", synthesize_step),
            ("link", link_step), ("write_report", report_step)]


def run(config):
    """One run a day. If today's run stopped halfway, it continues from the step that failed."""
    saved = ROOT / Path(config["paths"]["database"]).with_name("checkpoints.db")
    saved.parent.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    store = sqlite3.connect(saved)
    try:
        store.execute("CREATE TABLE IF NOT EXISTS progress (day TEXT PRIMARY KEY, done TEXT, state TEXT)")
        row = store.execute("SELECT done, state FROM progress WHERE day = ?", (today,)).fetchone()
        done, state = (str(row[0]).split(), json.loads(row[1])) if row else ([], {})
        order = steps(config)
        if not set(done) <= {name for name, _ in order}:  # saved by an older version
            done, state = [], {}
        todo = [(name, step) for name, step in order if name not in done]
        if done:
            print(f"Continuing the earlier run from: {todo[0][0]}")
        for name, step in todo:
            state.update(step(state))
            done.append(name)
            with store:
                store.execute("INSERT OR REPLACE INTO progress VALUES (?, ?, ?)", (today, " ".join(done), json.dumps(state)))
        with store:  # finished, so running again today starts afresh
            store.execute("DELETE FROM progress WHERE day = ?", (today,))
        return state
    finally:
        store.close()
