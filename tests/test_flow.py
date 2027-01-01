import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from newsax import collect, flow, rank, score
from newsax.report import render
from newsax.sources import Document


MARKS = {"relevance": 4, "novelty": 4, "frontier": 4, "linkage": 4, "reason": "fits"}


@mock.patch.object(score, "ask_json", side_effect=lambda *a: dict(MARKS))
class FlowTest(unittest.TestCase):
    def test_one_call_goes_from_sources_to_report(self, _):
        post = Document("https://e.com/1", "Agent memory", "About agents.", "blog", datetime.now(timezone.utc))
        with tempfile.TemporaryDirectory() as folder:
            config = {"paths": {"database": f"{folder}/t.db", "reports": f"{folder}/reports"},
                      "sources": {"days": 7, "arxiv_queries": [], "blogs": ["feed"]},
                      "ranking": {"candidates": 40, "top_k": 8, "threshold": 3.0}, "embeddings": {"model": "m"},
                      "llm": {"scoring": {"provider": "ollama", "model": "m"}}}
            with mock.patch.object(collect.blogs, "fetch", return_value=[post]), \
                 mock.patch.object(rank, "embed", side_effect=lambda m, texts: [[1.0]] * len(texts)):
                result = flow.run(config)
            text = Path(result["report"]).read_text(encoding="utf-8")
        self.assertIn("## 1. Agent memory", text)
        self.assertIn("<https://e.com/1>", text)

    def test_failed_run_continues_from_the_failed_step(self, _):
        post = Document("https://e.com/1", "Agent memory", "About agents.", "blog", datetime.now(timezone.utc))
        with tempfile.TemporaryDirectory() as folder:
            config = {"paths": {"database": f"{folder}/t.db", "reports": f"{folder}/reports"},
                      "sources": {"days": 7, "arxiv_queries": [], "blogs": ["feed"]},
                      "ranking": {"candidates": 40, "top_k": 8, "threshold": 3.0}, "embeddings": {"model": "m"},
                      "llm": {"scoring": {"provider": "ollama", "model": "m"}}}
            with mock.patch.object(collect.blogs, "fetch", return_value=[post]) as fetch:
                with mock.patch.object(rank, "embed", side_effect=RuntimeError("Ollama is off")), \
                     self.assertRaises(RuntimeError):
                    flow.run(config)
                with mock.patch.object(rank, "embed", side_effect=lambda m, texts: [[1.0]] * len(texts)):
                    result = flow.run(config)
            self.assertEqual(fetch.call_count, 1)  # collecting was not repeated
            self.assertIn("Agent memory", Path(result["report"]).read_text(encoding="utf-8"))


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
