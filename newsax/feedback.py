"""The reader's reactions to lines of a report."""
import json

KINDS = ("up", "down", "more", "stop", "note")
OPPOSITE = {"up": "down", "down": "up"}
MAX_NOTE = 2000


def current(db, report_id):
    """{line id: {kind: note}} for one report."""
    found = {}
    for line_id, kind, note in db.execute(
            "SELECT line_id, kind, note FROM feedback WHERE report_id = ? ORDER BY id", (report_id,)):
        found.setdefault(line_id, {})[kind] = note or ""
    return found


def react(db, report_id, line_id, kind, note=""):
    """Buttons switch on and off. A note replaces the earlier one, and an empty note removes it.

    Returns the line's reactions. Raises ValueError for a report or line that does not exist.
    """
    row = db.execute("SELECT body FROM reports WHERE id = ?", (report_id,)).fetchone()
    if not row or kind not in KINDS:
        raise ValueError("Unknown report or reaction.")
    report = json.loads(row[0])
    lines = report["summary"] + report.get("links", []) + [x for s in report["sections"] for x in s["lines"]]
    if line_id not in {x["id"] for x in lines}:
        raise ValueError("Unknown line.")
    note = note.strip()[:MAX_NOTE]
    where = "report_id = ? AND line_id = ? AND kind = ?"
    with db:
        had = db.execute(f"SELECT 1 FROM feedback WHERE {where}", (report_id, line_id, kind)).fetchone()
        db.execute(f"DELETE FROM feedback WHERE {where}", (report_id, line_id, kind))
        if note if kind == "note" else not had:
            if kind in OPPOSITE:
                db.execute(f"DELETE FROM feedback WHERE {where}", (report_id, line_id, OPPOSITE[kind]))
            db.execute("INSERT INTO feedback (report_id, line_id, kind, note) VALUES (?, ?, ?, ?)",
                       (report_id, line_id, kind, note if kind == "note" else None))
    return current(db, report_id).get(line_id, {})
