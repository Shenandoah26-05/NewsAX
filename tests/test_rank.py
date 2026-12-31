import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from newsax import db, rank
from newsax.llm import LLMError
from newsax.sources import Document

CONFIG = {"sources": {"days": 7}, "ranking": {"candidates": 2}, "embeddings": {"model": "m"}}
PROFILE = {"topics": ["agents"], "publications": [], "avoid": ["crypto"]}


def fake_embed(model, texts):
    return [[1.0, 0.0] if "agent" in t.lower() else [0.2, 1.0] for t in texts]


@mock.patch.object(rank, "embed", side_effect=fake_embed)
class RankTest(unittest.TestCase):
    def setUp(self):
        self.db = db.connect(":memory:")
        self.addCleanup(self.db.close)
        now = datetime.now(timezone.utc)
        for n, title in enumerate(["Cooking tips", "Agent design", "Crypto agent", "Garden notes"]):
            db.save_if_new(self.db, Document(f"https://e.com/{n}", title, f"Text {n}", "blog", now))

    def test_on_topic_comes_first_and_avoided_is_dropped(self, _):
        best = rank.rank(CONFIG, self.db, PROFILE)
        self.assertEqual(best[0][1], "Agent design")
        self.assertEqual(len(best), 2)
        self.assertNotIn("Crypto agent", [title for _, title, _ in best])

    def test_publication_gets_a_boost(self, _):
        best = rank.rank(CONFIG, self.db, {**PROFILE, "publications": ["e.com/3"]})
        self.assertEqual([title for _, title, _ in best], ["Agent design", "Garden notes"])


class ProfileTest(unittest.TestCase):
    def test_project_profile_loads(self):
        self.assertTrue(rank.load_profile()["topics"])

    def test_empty_profile_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.yaml"
            path.write_text("topics:\n", encoding="utf-8")
            with self.assertRaises(LLMError):
                rank.load_profile(path)


if __name__ == "__main__":
    unittest.main()
