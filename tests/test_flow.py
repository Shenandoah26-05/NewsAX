import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from newsax import collect, extract, flow, rank, score, synthesize
from newsax.sources import Document


MARKS = {"relevance": 4, "novelty": 4, "frontier": 4, "linkage": 4, "reason": "fits"}


def written(provider, model, prompt, schema, budget):
    if "themes" in schema["properties"]:
        return {"themes": []}
    return {"lines": []}


QUOTE = {"facts": [{"fact": "Agents remember.", "quote": "This post is about agents."}]}


@mock.patch.object(synthesize, "ask_json", side_effect=written)
@mock.patch.object(extract, "ask_json", return_value=QUOTE)
@mock.patch.object(score, "ask_json", side_effect=lambda *a: dict(MARKS))
class FlowTest(unittest.TestCase):
    def test_one_call_goes_from_sources_to_report(self, *_):
        post = Document("https://e.com/1", "Agent memory", "This post is about agents.", "blog", datetime.now(timezone.utc))
        with tempfile.TemporaryDirectory() as folder:
            config = {"paths": {"database": f"{folder}/t.db", "reports": f"{folder}/reports"},
                      "sources": {"days": 7, "arxiv_queries": [], "blogs": ["feed"]},
                      "ranking": {"candidates": 40, "top_k": 8, "threshold": 3.0, "facts_per_article": 4,
                                  "chunk_tokens": 100, "max_chunks": 3}, "embeddings": {"model": "m"}, "memory": {"link_similarity": 0.6},
                      "llm": {s: {"provider": "ollama", "model": "m"} for s in ("scoring", "extraction", "synthesis")}}
            with mock.patch.object(collect.blogs, "fetch", return_value=[post]), \
                 mock.patch.object(rank, "embed", side_effect=lambda m, texts: [[1.0]] * len(texts)):
                result = flow.run(config)
            text = Path(result["report"]).read_text(encoding="utf-8")
        self.assertIn("1. Agent memory <https://e.com/1>", text)
        self.assertIn('> "This post is about agents."', text)
        self.assertIn("- Agents remember.", text)

    def test_failed_run_continues_from_the_failed_step(self, *_):
        post = Document("https://e.com/1", "Agent memory", "This post is about agents.", "blog", datetime.now(timezone.utc))
        with tempfile.TemporaryDirectory() as folder:
            config = {"paths": {"database": f"{folder}/t.db", "reports": f"{folder}/reports"},
                      "sources": {"days": 7, "arxiv_queries": [], "blogs": ["feed"]},
                      "ranking": {"candidates": 40, "top_k": 8, "threshold": 3.0, "facts_per_article": 4,
                                  "chunk_tokens": 100, "max_chunks": 3}, "embeddings": {"model": "m"}, "memory": {"link_similarity": 0.6},
                      "llm": {s: {"provider": "ollama", "model": "m"} for s in ("scoring", "extraction", "synthesis")}}
            with mock.patch.object(collect.blogs, "fetch", return_value=[post]) as fetch:
                with mock.patch.object(rank, "embed", side_effect=RuntimeError("Ollama is off")), \
                     self.assertRaises(RuntimeError):
                    flow.run(config)
                with mock.patch.object(rank, "embed", side_effect=lambda m, texts: [[1.0]] * len(texts)):
                    result = flow.run(config)
            self.assertEqual(fetch.call_count, 1)  # collecting was not repeated
            self.assertIn("Agent memory", Path(result["report"]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
