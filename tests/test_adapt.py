import json
import unittest
from datetime import datetime, timezone
from unittest import mock

from newsax import db, queries, rank, score, taste
from newsax.feedback import react
from newsax.llm import LLMError
from newsax.sources import Document

CONFIG = {"embeddings": {"model": "e"}, "llm": {"extraction": {"provider": "ollama", "model": "m"}}}
ARTICLES = {"https://a.com/bench": "Benchmark one", "https://b.com/bench2": "Benchmark two",
            "https://c.com/tool": "Tool guide"}
REPORT = {"summary": [{"id": "L1", "text": "x", "ids": [1]}], "sections": [],
          "facts": [{"id": 1, "url": "https://a.com/bench"}]}


def fake_embed(model, texts):
    return [[1.0, 0.0] if t.startswith("Benchmark") else [0.0, 1.0] for t in texts]


@mock.patch.object(rank, "embed", side_effect=fake_embed)
class TasteTest(unittest.TestCase):
    def setUp(self):
        self.db = db.connect(":memory:")
        self.addCleanup(self.db.close)
        for url, title in ARTICLES.items():
            db.save_if_new(self.db, Document(url, title, title, "blog", datetime.now(timezone.utc)))
        with self.db:
            self.db.execute("INSERT INTO reports (body) VALUES (?)", (json.dumps(REPORT),))

    def changes(self):
        items = [("https://b.com/bench2", [1.0, 0.0]), ("https://c.com/tool", [0.0, 1.0])]
        return taste.adjust(CONFIG, self.db, items)

    def test_thumbs_down_lowers_similar_items_only(self, _):
        react(self.db, 1, "L1", "down")
        changes = self.changes()
        self.assertLess(changes["https://b.com/bench2"], -0.2)
        self.assertEqual(changes["https://c.com/tool"], 0)

    def test_old_reactions_fade(self, _):
        react(self.db, 1, "L1", "up")
        fresh = self.changes()["https://b.com/bench2"]
        with self.db:
            self.db.execute("UPDATE feedback SET created = datetime('now', '-42 days')")
        self.assertAlmostEqual(self.changes()["https://b.com/bench2"], fresh / 4, places=3)

    def test_stop_showing_removes_the_same_story(self, _):
        react(self.db, 1, "L1", "stop")
        self.assertIsNone(self.changes()["https://b.com/bench2"])
        self.assertEqual(self.changes()["https://c.com/tool"], 0)

    def test_disliked_item_drops_in_the_ranking(self, _):
        config = {**CONFIG, "sources": {"days": 7}, "ranking": {"candidates": 10}}
        profile = {"topics": ["Benchmark research"], "publications": [], "avoid": []}
        before = {u: s for s, _, u in rank.rank(config, self.db, profile)}
        react(self.db, 1, "L1", "down")
        after = {u: s for s, _, u in rank.rank(config, self.db, profile)}
        self.assertLess(after["https://b.com/bench2"], before["https://b.com/bench2"])

    def test_preferences_reach_the_scoring_prompt(self, _):
        answer = {**{k: 3 for k in score.WEIGHTS}, "reason": "r"}
        with mock.patch.object(score, "ask_json", return_value=answer) as ask:
            score.score_one(CONFIG["llm"]["extraction"], ["a"], "t", "b", ["Wants fewer benchmarks."])
        self.assertIn("Wants fewer benchmarks.", ask.call_args.args[2])

    def test_queries_change_after_feedback(self, _):
        plain = {"queries": ["should be ignored"], "explore": "new area"}
        adapted = {"queries": ["practical agent tools"], "explore": "new area"}
        with mock.patch.object(queries, "ask_json", side_effect=[plain, adapted]) as ask:
            self.assertEqual(queries.build_queries(CONFIG, self.db, ["agents"], []), ["new area"])
            self.assertEqual(queries.build_queries(CONFIG, self.db, ["agents"], []), ["new area"])
            found = queries.build_queries(CONFIG, self.db, ["agents"], ["Likes tools."])
        self.assertEqual(found, ["practical agent tools", "new area"])
        self.assertEqual(ask.call_count, 2)

    def test_a_failed_model_call_leaves_the_fixed_queries(self, _):
        errors = []
        with mock.patch.object(queries, "ask_json", side_effect=LLMError("off")):
            self.assertEqual(queries.build_queries(CONFIG, self.db, ["a"], [], errors), [])
        self.assertEqual(len(errors), 1)


if __name__ == "__main__":
    unittest.main()
