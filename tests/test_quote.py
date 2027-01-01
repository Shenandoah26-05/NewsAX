import unittest

from newsax.quote import quote_in_text

TEXT = "The team\u2019s new model is much faster.\nIt uses   less memory than before, they report."


class QuoteTest(unittest.TestCase):
    def test_real_quote_is_kept_despite_small_differences(self):
        for quote in ("The team's new model is much faster.", '"it uses less memory than before"',
                      "model is much faster. It uses less memory"):
            with self.subTest(quote):
                self.assertTrue(quote_in_text(quote, TEXT))

    def test_fake_or_altered_quote_is_dropped(self):
        for quote in ("The new model is ten times faster.", "It uses more memory than before",
                      "eam's new model is much faste", "much faster", ""):
            with self.subTest(quote):
                self.assertFalse(quote_in_text(quote, TEXT))


if __name__ == "__main__":
    unittest.main()
