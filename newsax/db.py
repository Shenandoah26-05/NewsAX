"""SQLite storage, including the list of every article already seen."""
import hashlib
import sqlite3
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent.parent

SCHEMA = """
CREATE TABLE IF NOT EXISTS seen (
    url_hash     TEXT PRIMARY KEY,
    content_hash TEXT,
    url          TEXT NOT NULL,
    first_seen   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS seen_content ON seen (content_hash);

CREATE TABLE IF NOT EXISTS articles (
    id        INTEGER PRIMARY KEY,
    url       TEXT NOT NULL UNIQUE,
    title     TEXT NOT NULL,
    source    TEXT NOT NULL,
    published TEXT,
    body      TEXT,
    score     REAL
);
CREATE TABLE IF NOT EXISTS scores (
    url    TEXT NOT NULL,
    key    TEXT NOT NULL,  -- which model, topics and prompt produced the answer
    answer TEXT NOT NULL,
    PRIMARY KEY (url, key)
);
CREATE TABLE IF NOT EXISTS facts (
    id         INTEGER PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles (id),
    text       TEXT NOT NULL,
    quote      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS extractions (
    article_id INTEGER PRIMARY KEY REFERENCES articles (id),
    key        TEXT NOT NULL  -- which model and settings produced the facts
);
CREATE TABLE IF NOT EXISTS reports (
    id      INTEGER PRIMARY KEY,
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    body    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS daily_queries (
    key     TEXT PRIMARY KEY,
    queries TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS preferences (
    feedback_id INTEGER PRIMARY KEY,  -- the note it was learned from
    note        TEXT NOT NULL,
    text        TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fact_vectors (
    fact_id INTEGER PRIMARY KEY,
    model   TEXT NOT NULL,
    text    TEXT NOT NULL,
    vector  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
    id        INTEGER PRIMARY KEY,
    report_id INTEGER NOT NULL REFERENCES reports (id),
    line_id   TEXT NOT NULL,
    kind      TEXT NOT NULL,
    note      TEXT,
    created   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def connect(path):
    """Opens the database, creating the file and tables if needed. Relative paths start at the project."""
    if str(path) != ":memory:":
        path = ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db


def normalize_url(url):
    """Makes links to the same page look the same."""
    parts = urlsplit(url.strip())
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                       if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid")])
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), query, ""))


def _hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _content_hash(text):
    words = " ".join((text or "").split()).lower()
    return _hash(words) if words else None


def _mark(db, url, text):
    url = normalize_url(url)
    url_hash, content_hash = _hash(url), _content_hash(text)
    if db.execute("SELECT 1 FROM seen WHERE url_hash = ? OR content_hash = ?",
                  (url_hash, content_hash)).fetchone():
        return False
    db.execute("INSERT INTO seen (url_hash, content_hash, url) VALUES (?, ?, ?)",
               (url_hash, content_hash, url))
    return True


def mark_seen(db, url, text=None):
    """Records an item. Returns True if it is new, False if its link or text was seen before."""
    with db:
        return _mark(db, url, text)


def save_if_new(db, document):
    """Stores a Document unless it was seen before. Returns True if it was stored."""
    # OpenAlex often lists a paper we already have under a different link
    if document.source == "openalex" and db.execute(
            "SELECT 1 FROM articles WHERE lower(title) = lower(?)", (document.title,)).fetchone():
        return False
    with db:  # one transaction, so an item is never marked seen without being stored
        if not _mark(db, document.url, document.text):
            return False
        db.execute("INSERT INTO articles (url, title, source, published, body) VALUES (?, ?, ?, ?, ?)",
                   (normalize_url(document.url), document.title, document.source,
                    document.published.isoformat(), document.text))
    return True
