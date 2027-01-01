"""Checks that a quote really is in the article, so invented quotes are dropped."""
import re
import unicodedata

MIN_WORDS = 5  # a very short quote would match almost anything
_MARKS = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
                        "\u2013": "-", "\u2014": "-"})


def _tidy(text):
    """Evens out differences that do not change the words: spacing, capitals and quote styles."""
    return " ".join(unicodedata.normalize("NFKC", text or "").translate(_MARKS).split()).casefold()


def quote_in_text(quote, text):
    # the model may add quotation marks or change the closing punctuation
    wanted = _tidy(quote).strip(" \"'.,;:!?")
    if len(wanted.split()) < MIN_WORDS:
        return False
    # whole words only, so a quote cannot start or stop in the middle of one
    return re.search(rf"(?<!\w){re.escape(wanted)}(?!\w)", _tidy(text)) is not None
