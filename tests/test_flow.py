import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from newsax import collect, flow, rank
from newsax.report import render
from newsax.sources import Document


class FlowTest(unittest.TestCase):
    def test_one_call_goes_from_sources_to_report(self):
        post = Document("https://e.com/1", "Agent memory", "About agents.", "blog", datetime.now(timezone.utc))
        with tempfile.TemporaryDirectory() as folder:
            config = {"paths": {"database": f"{folder}/t.db", "reports": f"{folder}/reports"},
                      "sources": {"days": 7, "arxiv_queries": [], "blogs": []},
                      "ranking": {"candidates": 40, "top_k": 8}, "embeddings": {"model": "m"}}
            with mock.patch.object(collect.blogs, "fetch", return_value=[post]), \
                 mock.patch.object(rank, "embed", side_effect=lambda m, texts: [[1.0]] * len(texts)):
                result = flow.run(config)
            text = Path(result["report"]).read_text(encoding="utf-8")
        self.assertIn("## 1. Agent memory", text)
        self.assertIn("<https://e.com/1>", text)


class ReportTest(unittest.TestCase):
    def test_web_text_cannot_inject_links_or_html(self):
        item = (0.5, "[click](http://bad) <script>", "https://e.com/a b", "blog", "2026-12-30", "x\n# heading")
        text = render([item], "2027-01-01")
        self.assertNotIn("<script>", text)
        self.assertNotIn("[click]", text)
        self.assertNotIn("\n# heading", text)
        self.assertIn("<https://e.com/a%20b>", text)


if __name__ == "__main__":
    unittest.main()
