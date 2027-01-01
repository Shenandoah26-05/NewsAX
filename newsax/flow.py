"""The daily run as a LangGraph flow: collect, rank, score, then write the report."""
from datetime import date
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from .collect import collect
from .db import ROOT, connect
from .rank import load_profile, rank
from .report import render
from .score import score


class State(TypedDict, total=False):
    errors: list
    candidates: list  # (similarity, title, url), best first
    best: list  # (score, title, url, reason), best first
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

    def report_step(state):
        def details(db):
            query = "SELECT source, published, body FROM articles WHERE url = ?"
            return [(total, title, url, *db.execute(query, (url,)).fetchone(), reason)
                    for total, title, url, reason in state["best"]]

        today = date.today().isoformat()
        folder = ROOT / config["paths"]["reports"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"report-{today}.md"
        path.write_text(render(with_db(details), today, state["errors"]), encoding="utf-8")
        return {"report": str(path)}

    graph = StateGraph(State)
    graph.add_node("collect", collect_step)
    graph.add_node("rank", rank_step)
    graph.add_node("score", score_step)
    graph.add_node("write_report", report_step)
    graph.add_edge(START, "collect")
    graph.add_edge("collect", "rank")
    graph.add_edge("rank", "score")
    graph.add_edge("score", "write_report")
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
