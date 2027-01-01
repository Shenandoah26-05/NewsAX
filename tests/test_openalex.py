import unittest
from datetime import date, datetime, timezone

from newsax import db
from newsax.sources import Document, openalex

WORK = {"title": "A  paper", "publication_date": "2026-12-30", "doi": "https://doi.org/10.1/x",
        "abstract_inverted_index": {"agents": [1], "Small": [0], "plan": [2]}, "primary_location": None}


class OpenAlexTest(unittest.TestCase):
    def test_work_becomes_a_document(self):
        found = openalex.parse({"results": [WORK, {**WORK, "abstract_inverted_index": None}]})
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0].title, found[0].text, found[0].url),
                         ("A paper", "Small agents plan", "https://doi.org/10.1/x"))

    def test_only_the_wanted_dates_are_asked_for(self):
        url = openalex.build_url("x", datetime(2026, 12, 25, tzinfo=timezone.utc), 5, today=date(2027, 1, 1))
        self.assertIn("from_publication_date%3A2026-12-25", url)
        self.assertIn("to_publication_date%3A2027-01-01", url)

    def test_paper_already_stored_under_another_link_is_skipped(self):
        connection = db.connect(":memory:")
        self.addCleanup(connection.close)
        now = datetime.now(timezone.utc)
        db.save_if_new(connection, Document("https://arxiv.org/abs/1", "A Paper", "one", "arxiv", now))
        self.assertFalse(db.save_if_new(connection, Document("https://doi.org/1", "a paper", "two", "openalex", now)))


if __name__ == "__main__":
    unittest.main()
