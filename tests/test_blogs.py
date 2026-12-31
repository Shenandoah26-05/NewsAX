import unittest
from datetime import datetime, timezone
from unittest import mock

from newsax.sources import blogs

FEED = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>A blog</title>
<item><title>New post</title><link>https://example.com/new</link>
<pubDate>Wed, 30 Dec 2026 10:00:00 GMT</pubDate><description>Feed summary</description></item>
<item><title>Old post</title><link>https://example.com/old</link>
<pubDate>Sun, 01 Nov 2026 10:00:00 GMT</pubDate><description>Old summary</description></item>
</channel></rss>"""

PAGE = b"""<html><body><nav>Home About Subscribe</nav><article><h1>New post</h1>
<p>Small language models are getting much better at following instructions.</p>
<p>This post explains the method and shows what changed in the results.</p>
</article><footer>Cookie settings</footer></body></html>"""


def fake_download(url):
    if url == "https://broken.example/feed":
        raise OSError("connection refused")
    return FEED if url.endswith("/feed") else PAGE


@mock.patch.object(blogs, "_download", side_effect=fake_download)
class BlogTest(unittest.TestCase):
    feeds = ["https://broken.example/feed", "https://example.com/feed"]
    since = datetime(2026, 12, 1, tzinfo=timezone.utc)

    def test_clean_text_from_new_posts_and_broken_feed_is_skipped(self, _):
        errors = []
        found = blogs.fetch("", self.since, self.feeds, errors=errors)
        self.assertEqual([d.title for d in found], ["New post"])
        self.assertIn("language models", found[0].text)
        self.assertNotIn("Cookie", found[0].text)
        self.assertNotIn("Subscribe", found[0].text)
        self.assertEqual(len(errors), 1)

    def test_query_filters_posts(self, _):
        self.assertEqual(blogs.fetch("quantum", self.since, self.feeds), [])


class SafetyTest(unittest.TestCase):
    def test_local_files_are_never_opened(self):
        with self.assertRaises(ValueError):
            blogs._download("file:///C:/Windows/win.ini")


if __name__ == "__main__":
    unittest.main()
