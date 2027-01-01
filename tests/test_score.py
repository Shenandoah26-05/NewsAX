import unittest
from datetime import datetime, timezone
from unittest import mock

from newsax import db, score
from newsax.llm import LLMError
from newsax.sources import Document

CONFIG = {"llm": {"scoring": {"provider": "ollama", "model": "m"}}, "ranking": {"threshold": 3.0, "top_k": 2}}
PROFILE = {"topics": ["agents"]}
MARKS = {"Great": 5, "Good": 4, "Fair": 3, "Weak": 1}


def answer(n):
    return {**{k: n for k in score.WEIGHTS}, "reason": "because"}


def fake_ask(provider, model, prompt, schema, budget):
    return answer(next(n for title, n in MARKS.items() if f"Title: {title}" in prompt))


class ScoreTest(unittest.TestCase):
    def setUp(self):
        self.db = db.connect(":memory:")
        self.addCleanup(self.db.close)
        now = datetime.now(timezone.utc)
        for title in MARKS:
            db.save_if_new(self.db, Document(f"https://e.com/{title}", title, f"About {title}", "blog", now))
        self.candidates = [(0.1, t, f"https://e.com/{t}") for t in reversed(list(MARKS))]

    def test_best_first_above_threshold_and_capped(self):
        with mock.patch.object(score, "ask_json", side_effect=fake_ask):
            best = score.score(CONFIG, self.db, PROFILE, self.candidates, [])
        self.assertEqual([title for _, title, _, _ in best], ["Great", "Good"])

    def test_scores_are_reused(self):
        with mock.patch.object(score, "ask_json", side_effect=fake_ask) as ask:
            score.score(CONFIG, self.db, PROFILE, self.candidates, [])
            score.score(CONFIG, self.db, PROFILE, self.candidates, [])
        self.assertEqual(ask.call_count, len(MARKS))

    def test_out_of_range_marks_are_limited(self):
        with mock.patch.object(score, "ask_json", return_value=answer(40)):
            self.assertEqual(score.score_one(CONFIG["llm"]["scoring"], ["a"], "t", "b")["total"], 5.0)

    def test_one_failure_is_skipped_but_total_failure_stops(self):
        errors = []
        with mock.patch.object(score, "ask_json", side_effect=[LLMError("bad"), answer(5), answer(5), answer(5)]):
            self.assertEqual(len(score.score(CONFIG, self.db, PROFILE, self.candidates, errors)), 2)
        self.assertEqual(len(errors), 1)
        with mock.patch.object(score, "ask_json", side_effect=LLMError("down")), self.assertRaises(LLMError):
            score.score({**CONFIG, "llm": {"scoring": {"provider": "ollama", "model": "x"}}},
                        self.db, PROFILE, self.candidates, [])

    def test_places_are_held_for_blog_posts(self):
        now = datetime.now(timezone.utc)
        for n in range(3):
            db.save_if_new(self.db, Document(f"https://p.com/{n}", f"Paper {n}", f"p{n}", "arxiv", now))
        passed = [(5.0, "Paper 0", "https://p.com/0", ""), (4.9, "Paper 1", "https://p.com/1", ""),
                  (4.8, "Paper 2", "https://p.com/2", ""), (3.1, "Great", "https://e.com/Great", "")]
        self.assertEqual([t for _, t, _, _ in score.pick(self.db, passed, 3, 1)], ["Paper 0", "Paper 1", "Great"])
        self.assertEqual(len(score.pick(self.db, passed[:3], 3, 1)), 3)  # no posts: papers fill up


if __name__ == "__main__":
    unittest.main()
