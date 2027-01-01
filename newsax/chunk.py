"""Splits long articles into pieces that fit the model's budget."""
import math

# A cautious estimate without a tokenizer: English is about 4 bytes a token, and
# scripts such as Chinese use about 3 bytes for one token.
BYTES_PER_TOKEN = 3


def estimate_tokens(text):
    return math.ceil(len(text.encode()) / BYTES_PER_TOKEN)


def _split_long(line, limit):
    """Cuts a line that is too big on its own, between words where possible."""
    while len(line.encode()) > limit:
        head = line.encode()[:limit].decode(errors="ignore")  # never cuts a character in half
        space = head.rfind(" ")
        cut = space if space > 0 else len(head)
        yield line[:cut]
        line = line[cut:].lstrip()
    if line:
        yield line


def chunk(text, max_tokens):
    """Pieces of at most `max_tokens` (estimated), broken between paragraphs where possible."""
    limit = max_tokens * BYTES_PER_TOKEN
    if limit < 4:
        raise ValueError("max_tokens is too small")
    chunks, current, size = [], [], 0
    for line in (text or "").splitlines():
        for part in _split_long(line.strip(), limit):
            length = len(part.encode()) + 1  # the line break
            if current and size + length - 1 > limit:
                chunks.append("\n".join(current))
                current, size = [], 0
            current.append(part)
            size += length
    if current:
        chunks.append("\n".join(current))
    return chunks
