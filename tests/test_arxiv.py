import unittest
from datetime import datetime, timezone
from unittest import mock

from newsax.sources import arxiv

FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2612.00002v1</id>
    <published>2026-12-30T10:00:00Z</published>
    <title>A newer
      paper</title>
    <summary>  First line
      second line. </summary>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2611.00001v1</id>
    <published>2026-11-01T10:00:00Z</published>
    <title>An older paper</title>
    <summary>Text.</summary>
  </entry>
</feed>"""


class ArxivTest(unittest.TestCase):
    def test_entries_are_read_and_tidied(self):
        newer = arxiv.parse(FEED)[0]
        self.assertEqual(newer.title, "A newer paper")
        self.assertEqual(newer.text, "First line second line.")
        self.assertEqual(newer.source, "arxiv")

    def test_since_leaves_out_older_papers(self):
        with mock.patch.object(arxiv, "_download", return_value=FEED):
            found = arxiv.fetch("x", since=datetime(2026, 12, 1, tzinfo=timezone.utc))
        self.assertEqual([d.title for d in found], ["A newer paper"])

    def test_bad_reply_is_an_error(self):
        with self.assertRaises(arxiv.SourceError):
            arxiv.parse(b"<html>busy")

    def test_query_is_sent_as_a_phrase(self):
        self.assertIn("search_query=all%3A%22small+models%22", arxiv.build_url('small "models', 5).replace("++", "+"))


if __name__ == "__main__":
    unittest.main()
