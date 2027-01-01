import unittest
from datetime import datetime, timezone
from unittest import mock

from newsax import db, facts
from newsax.sources import Document

CONFIG = {"llm": {"extraction": {"provider": "ollama", "model": "m"}},
          "ranking": {"facts_per_article": 4, "chunk_tokens": 100, "max_chunks": 3}}
URL = "https://e.com/1"
FOUND = [{"fact": "It is faster.", "quote": "The new model is much faster."}]


class FactsTest(unittest.TestCase):
    def setUp(self):
        self.db = db.connect(":memory:")
        self.addCleanup(self.db.close)
        db.save_if_new(self.db, Document(URL, "A post", "Text", "blog", datetime.now(timezone.utc)))

    def test_facts_trace_back_and_are_extracted_once(self):
        with mock.patch.object(facts, "extract", return_value=FOUND) as extract:
            first = facts.facts_for(CONFIG, self.db, URL)
            self.assertEqual(facts.facts_for(CONFIG, self.db, URL), first)
        self.assertEqual(extract.call_count, 1)
        source = self.db.execute("SELECT a.url FROM facts f JOIN articles a ON a.id = f.article_id "
                                 "WHERE f.id = ?", (first[0]["id"],)).fetchone()[0]
        self.assertEqual((first[0]["url"], source), (URL, URL))

    def test_article_without_facts_is_not_read_again(self):
        with mock.patch.object(facts, "extract", return_value=[]) as extract:
            self.assertEqual(facts.facts_for(CONFIG, self.db, URL), [])
            self.assertEqual(facts.facts_for(CONFIG, self.db, URL), [])
        self.assertEqual(extract.call_count, 1)

    def test_new_model_replaces_old_facts(self):
        other = {**CONFIG, "llm": {"extraction": {"provider": "ollama", "model": "other"}}}
        with mock.patch.object(facts, "extract", return_value=FOUND):
            facts.facts_for(CONFIG, self.db, URL)
            self.assertEqual(len(facts.facts_for(other, self.db, URL)), 1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM facts").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
