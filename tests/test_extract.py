import unittest
from unittest import mock

from newsax import extract

CONFIG = {"llm": {"extraction": {"provider": "ollama", "model": "m"}},
          "ranking": {"facts_per_article": 4, "chunk_tokens": 10, "max_chunks": 3}}
LONG = "\n".join(f"This is quote number {n}." for n in range(9))  # one piece per paragraph


def fact(n):
    return {"fact": f"fact {n}", "quote": f"This is quote number {n}."}


class ExtractTest(unittest.TestCase):
    def test_only_first_pieces_are_read_and_places_are_shared(self):
        answers = [{"facts": [fact(1), fact(2), fact(3)]}, {"facts": [fact(4), fact(1)]}, {"facts": [fact(5)]}]
        with mock.patch.object(extract, "ask_json", side_effect=answers) as ask:
            found = extract.extract(CONFIG, "t", LONG)
        self.assertEqual(ask.call_count, 3)
        self.assertEqual([f["fact"] for f in found], ["fact 1", "fact 4", "fact 5", "fact 2"])

    def test_facts_without_a_quote_are_dropped(self):
        answer = {"facts": [{"fact": "no quote", "quote": "  "}, {"fact": "none"}, "text", fact(1)]}
        with mock.patch.object(extract, "ask_json", return_value=answer):
            self.assertEqual(extract.extract(CONFIG, "t", "This is quote number 1."), [fact(1)])

    def test_a_fake_quote_is_dropped(self):
        answer = {"facts": [fact(1), {"fact": "made up", "quote": "Nobody ever wrote this sentence."}]}
        with mock.patch.object(extract, "ask_json", return_value=answer):
            self.assertEqual(extract.extract(CONFIG, "t", "This is quote number 1."), [fact(1)])


if __name__ == "__main__":
    unittest.main()
