"""Keeps extracted facts in the database, so each article is only read once."""
import hashlib
import json

from .extract import PROMPT, extract


def _settings_key(config):
    ranking, llm = config["ranking"], config["llm"]["extraction"]
    settings = [llm["provider"], llm["model"], PROMPT,
                ranking["facts_per_article"], ranking["chunk_tokens"], ranking["max_chunks"]]
    return hashlib.sha256(json.dumps(settings).encode()).hexdigest()


def facts_for(config, db, url):
    """The article's facts as {"id", "fact", "quote", "url", "title"}, extracting them on first use."""
    article_id, title, body = db.execute("SELECT id, title, body FROM articles WHERE url = ?", (url,)).fetchone()
    key = _settings_key(config)
    if not db.execute("SELECT 1 FROM extractions WHERE article_id = ? AND key = ?", (article_id, key)).fetchone():
        found = extract(config, title, body)
        with db:  # old facts are replaced only once the new ones are ready
            db.execute("DELETE FROM facts WHERE article_id = ?", (article_id,))
            db.executemany("INSERT INTO facts (article_id, text, quote) VALUES (?, ?, ?)",
                           [(article_id, f["fact"], f["quote"]) for f in found])
            # remembered even when there were no facts, so the article is not read again
            db.execute("INSERT OR REPLACE INTO extractions (article_id, key) VALUES (?, ?)", (article_id, key))
    rows = db.execute("SELECT id, text, quote FROM facts WHERE article_id = ? ORDER BY id", (article_id,))
    return [{"id": i, "fact": text, "quote": quote, "url": url, "title": title} for i, text, quote in rows]
