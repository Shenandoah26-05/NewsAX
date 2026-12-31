import tempfile
import unittest
from pathlib import Path

from newsax import db


class SeenListTest(unittest.TestCase):
    def setUp(self):
        self.db = db.connect(":memory:")
        self.addCleanup(self.db.close)

    def test_saved_item_is_recognised_the_second_time(self):
        self.assertTrue(db.mark_seen(self.db, "https://example.com/post", "Some text"))
        self.assertFalse(db.mark_seen(self.db, "https://example.com/post", "Some text"))

    def test_same_page_with_tracking_link_is_recognised(self):
        db.mark_seen(self.db, "https://example.com/post?id=1")
        self.assertFalse(db.mark_seen(self.db, "HTTPS://Example.com/post/?id=1&utm_source=x#top"))
        self.assertTrue(db.mark_seen(self.db, "https://example.com/post?id=2"))

    def test_same_text_at_another_link_is_recognised(self):
        db.mark_seen(self.db, "https://a.com/1", "The  same\nstory")
        self.assertFalse(db.mark_seen(self.db, "https://b.com/2", "the same story"))

    def test_items_without_text_do_not_match_each_other(self):
        self.assertTrue(db.mark_seen(self.db, "https://a.com/1"))
        self.assertTrue(db.mark_seen(self.db, "https://a.com/2", ""))

    def test_list_survives_reopening(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data" / "test.db"
            first = db.connect(path)
            db.mark_seen(first, "https://example.com/post")
            first.close()
            second = db.connect(path)
            self.assertFalse(db.mark_seen(second, "https://example.com/post"))
            second.close()


if __name__ == "__main__":
    unittest.main()
