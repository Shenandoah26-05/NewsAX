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
from .llm import LLMError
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

    return [("collect", collect_step), ("rank", rank_step), ("score", score_step), ("read_facts", facts_step),
            ("synthesize", synthesize_step), ("write_report", report_step)]


def run(config):
    """One run a day. If today's run stopped halfway, it continues from the step that failed."""
    saved = ROOT / Path(config["paths"]["database"]).with_name("checkpoints.db")
    saved.parent.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    store = sqlite3.connect(saved)
    try:
        store.execute("CREATE TABLE IF NOT EXISTS progress (day TEXT PRIMARY KEY, done INTEGER, state TEXT)")
        row = store.execute("SELECT done, state FROM progress WHERE day = ?", (today,)).fetchone()
        done, state = (row[0], json.loads(row[1])) if row else (0, {})
        order = steps(config)
        if done:
            print(f"Continuing the earlier run from: {order[done][0]}")
        for number in range(done, len(order)):
            state.update(order[number][1](state))
            with store:
                store.execute("INSERT OR REPLACE INTO progress VALUES (?, ?, ?)", (today, number + 1, json.dumps(state)))
        with store:  # finished, so running again today starts afresh
            store.execute("DELETE FROM progress WHERE day = ?", (today,))
        return state
    finally:
        store.close()
