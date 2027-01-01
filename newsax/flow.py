"""The daily run as a LangGraph flow: collect, rank, score, read for facts, then write the report."""
import json
from datetime import date
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from .collect import collect
from .db import ROOT, connect
from .facts import facts_for
from .llm import LLMError
from .rank import load_profile, rank
from .report import render
from .score import score
from .synthesize import synthesize


class State(TypedDict, total=False):
    errors: list
    candidates: list  # (similarity, title, url), best first
    best: list  # (score, title, url, reason), best first
    facts: list
    written: dict  # summary and sections
    report: str  # path of the written file


def build(config, checkpointer=None):
    # each step opens its own connection, because LangGraph may run steps on other threads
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

    graph = StateGraph(State)
    graph.add_node("collect", collect_step)
    graph.add_node("rank", rank_step)
    graph.add_node("score", score_step)
    graph.add_node("read_facts", facts_step)
    graph.add_node("synthesize", synthesize_step)
    graph.add_node("write_report", report_step)
    graph.add_edge(START, "collect")
    graph.add_edge("collect", "rank")
    graph.add_edge("rank", "score")
    graph.add_edge("score", "read_facts")
    graph.add_edge("read_facts", "synthesize")
    graph.add_edge("synthesize", "write_report")
    graph.add_edge("write_report", END)
    return graph.compile(checkpointer=checkpointer)


def run(config):
    """One run a day. If today's run stopped halfway, it continues from the step that failed."""
    saved = ROOT / Path(config["paths"]["database"]).with_name("checkpoints.db")
    saved.parent.mkdir(parents=True, exist_ok=True)
    thread = {"configurable": {"thread_id": date.today().isoformat()}}
    with SqliteSaver.from_conn_string(str(saved)) as checkpointer:
        graph = build(config, checkpointer)
        unfinished = graph.get_state(thread).next
        if unfinished:
            print(f"Continuing the earlier run from: {', '.join(unfinished)}")
        return graph.invoke(None if unfinished else {}, thread)
