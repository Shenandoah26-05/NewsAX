import unittest
from unittest import mock

from newsax import synthesize
from newsax.report import render

CONFIG = {"llm": {"synthesis": {"provider": "ollama", "model": "m"}}}
FACTS = [{"id": n, "fact": f"Fact {n}.", "quote": f"Quote {n}.", "url": f"https://e.com/{n % 2}", "title": "t"}
         for n in (1, 2, 3)]
ARTICLES = [(4.0, "First", "https://e.com/1", ""), (3.5, "Second", "https://e.com/0", "")]


def build(*answers):
    with mock.patch.object(synthesize, "ask_json", side_effect=list(answers)):
        return synthesize.synthesize(CONFIG, FACTS)


class SynthesizeTest(unittest.TestCase):
    def test_every_fact_is_covered_and_every_line_has_a_source(self):
        report = build(
            {"themes": [{"name": "Agents", "ids": [1, 2, 2, 99]}]},   # fact 3 forgotten, 99 made up
            {"lines": [{"text": "One.", "ids": [1]}, {"text": "No source.", "ids": [99]}]},  # fact 2 forgotten
            {"lines": []},
            {"lines": [{"text": "Big news.", "ids": [1]}, {"text": "Invented.", "ids": []}]})
        self.assertEqual([s["theme"] for s in report["sections"]], ["Agents", "Also worth knowing"])
        lines = [x for s in report["sections"] for x in s["lines"]]
        self.assertEqual([x["text"] for x in lines], ["One.", "Fact 2.", "Fact 3."])
        self.assertEqual([x["text"] for x in report["summary"]], ["Big news."])
        self.assertEqual(len({x["id"] for x in lines + report["summary"]}), 4)

        text = render(report, FACTS, ARTICLES, "2027-01-01")
        for line in text.split("## Sources")[0].splitlines():
            if line.startswith("- "):
                self.assertIn("](<https://e.com/", line)
        self.assertIn('> "Quote 2."', text)

    def test_no_facts_means_no_model_calls(self):
        with mock.patch.object(synthesize, "ask_json") as ask:
            self.assertEqual(synthesize.synthesize(CONFIG, []), {"summary": [], "sections": []})
        ask.assert_not_called()

    def test_web_text_cannot_inject_links_or_html(self):
        report = {"summary": [], "sections": [{"theme": "# x", "lines": [
            {"text": "[click](http://bad) <script>", "ids": [1]}]}]}
        text = render(report, FACTS, ARTICLES, "2027-01-01")
        self.assertNotIn("<script>", text)
        self.assertNotIn("[click]", text)


if __name__ == "__main__":
    unittest.main()
