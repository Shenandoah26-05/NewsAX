import unittest
from datetime import datetime, timezone
from unittest import mock

from newsax import collect, db
from newsax.sources import Document

NOW = datetime.now(timezone.utc)
PAPER = Document("http://arxiv.org/abs/1", "Paper", "About agents.", "arxiv", NOW)
POST = Document("https://example.com/post?utm_source=rss", "Post", "About memory.", "blog", NOW)
CONFIG = {"sources": {"days": 7, "arxiv_queries": ["a", "b"], "blogs": ["feed"]}}


class CollectTest(unittest.TestCase):
    def setUp(self):
        self.db = db.connect(":memory:")
        self.addCleanup(self.db.close)

    def run_collect(self, arxiv_result):
        with mock.patch.object(collect.arxiv, "fetch", side_effect=arxiv_result), \
             mock.patch.object(collect.blogs, "fetch", return_value=[POST]):
            return collect.collect(CONFIG, self.db)

    def test_second_run_adds_no_repeats(self):
        # both queries return the same paper
        self.assertEqual(self.run_collect([[PAPER], [PAPER]]), (3, 2, []))
        self.assertEqual(self.run_collect([[PAPER], [PAPER]]), (3, 0, []))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM articles").fetchone()[0], 2)

    def test_failing_source_does_not_stop_the_run(self):
        found, added, errors = self.run_collect(collect.arxiv.SourceError("down"))
        self.assertEqual((found, added, len(errors)), (1, 1, 2))

    def test_unexpected_error_in_one_feed_keeps_the_others(self):
        config = {"sources": {"days": 7, "arxiv_queries": [], "blogs": ["bad", "good"]}}
        with mock.patch.object(collect.blogs, "fetch", side_effect=[RuntimeError("odd"), [POST]]):
            found, added, errors = collect.collect(config, self.db)
        self.assertEqual((found, added, len(errors)), (1, 1, 1))


if __name__ == "__main__":
    unittest.main()
