import json
import unittest
from datetime import datetime, timezone
from unittest import mock

from newsax import db, history, rank
from newsax.report import render
from newsax.sources import Document

CONFIG = {"embeddings": {"model": "e"}, "memory": {"link_similarity": 0.6}}
OLD = {"articles": [[4.0, "Old post", "https://e.com/old", ""]],
       "facts": [{"id": 1, "fact": "Memory attacks were shown.", "quote": "q", "url": "https://e.com/old",
                  "title": "Old post"}]}
NEW = [{"id": 7, "fact": "A memory defence appears.", "quote": "q", "url": "https://e.com/new", "title": "New post"}]
ARTICLES = [(4.0, "New post", "https://e.com/new", "")]


def fake_embed(model, texts):
    return [[1.0, 0.0] if "memory" in t.lower() else [0.0, 1.0] for t in texts]


@mock.patch.object(rank, "embed", side_effect=fake_embed)
class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.db = db.connect(":memory:")
        self.addCleanup(self.db.close)

    def save(self, report, age):
        with self.db:
            self.db.execute("INSERT INTO reports (created, body) VALUES (datetime('now', ?), ?)",
                            (f"-{age} days", json.dumps(report)))

    def test_links_to_a_real_earlier_item(self, _):
        self.save(OLD, 2)
        links = history.find_links(CONFIG, self.db, NEW, ARTICLES)
        self.assertEqual((links[0]["earlier"]["title"], links[0]["ids"]), ("Old post", [7]))
        text = render({"summary": [], "sections": [], "links": links}, NEW, ARTICLES, "2027-01-03")
        self.assertIn("Memory attacks were shown.", text)
        self.assertIn("<https://e.com/old>", text)

    def test_unrelated_or_same_day_items_are_not_linked(self, _):
        self.save(OLD, 0)  # today's own report is not "earlier"
        self.assertEqual(history.find_links(CONFIG, self.db, NEW, ARTICLES), [])
        self.save(OLD, 2)
        other = [{**NEW[0], "fact": "Robots walk."}]
        self.assertEqual(history.find_links(CONFIG, self.db, other, ARTICLES), [])

    def test_an_article_shown_on_an_earlier_day_is_not_ranked_again(self, _):
        now = datetime.now(timezone.utc)
        for name in ("old", "new"):
            db.save_if_new(self.db, Document(f"https://e.com/{name}", f"{name} memory", name, "blog", now))
        self.save(OLD, 1)
        config = {**CONFIG, "sources": {"days": 7}, "ranking": {"candidates": 10}}
        best = rank.rank(config, self.db, {"topics": ["memory"], "publications": [], "avoid": []})
        self.assertEqual([url for _, _, url in best], ["https://e.com/new"])


if __name__ == "__main__":
    unittest.main()
