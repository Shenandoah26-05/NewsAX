import unittest
from unittest import mock

from newsax import llm
from newsax.chunk import chunk, estimate_tokens
from newsax.config import load


class ChunkTest(unittest.TestCase):
    def check(self, text, limit):
        pieces = chunk(text, limit)
        self.assertTrue(all(estimate_tokens(p) <= limit for p in pieces))
        self.assertEqual("".join("".join(pieces).split()), "".join(text.split()))  # nothing lost
        return pieces

    def test_short_article_stays_whole(self):
        self.assertEqual(self.check("One.\nTwo.", 100), ["One.\nTwo."])

    def test_breaks_between_paragraphs(self):
        self.assertEqual(self.check("aaaa bbbb\ncccc dddd", 4), ["aaaa bbbb", "cccc dddd"])

    def test_huge_paragraph_and_unbroken_text_are_cut(self):
        self.check("word " * 5000, 50)
        self.check("x" * 1000, 10)
        self.check("漢字" * 500, 10)

    def test_empty_article_gives_nothing(self):
        self.assertEqual(chunk("", 10), [])

    def test_oversized_call_is_never_sent(self):
        with mock.patch.object(llm, "post") as post, self.assertRaises(llm.LLMError):
            llm.ask_json("ollama", "m", "x" * 200000, {}, {"context": 64000, "output": 16000})
        post.assert_not_called()

    def test_configured_chunk_size_fits_the_budget(self):
        config = load()
        self.assertLessEqual(config["ranking"]["chunk_tokens"], config["budget"]["content"])


if __name__ == "__main__":
    unittest.main()
