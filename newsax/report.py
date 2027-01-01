"""Writes the plain Markdown report."""
import re

PREVIEW = 300  # characters of each article shown in the report


def _plain(text):
    """Text from the web, on one line and unable to form Markdown links or HTML."""
    return re.sub(r"([\\`*_\[\]<>#|])", r"\\\1", " ".join((text or "").split()))


def _preview(body):
    text = " ".join((body or "").split())
    return text if len(text) <= PREVIEW else text[:PREVIEW].rsplit(" ", 1)[0] + "..."


def render(items, date, errors=()):
    """`items` are (score, title, url, source, published, body[, reason]), best first."""
    lines = [f"# Morning report, {date}", ""]
    if not items:
        lines += ["Nothing new that matches your topics.", ""]
    for number, (score, title, url, source, published, body, *reason) in enumerate(items, 1):
        link = url.replace(" ", "%20").replace("<", "%3C").replace(">", "%3E")
        lines += [f"## {number}. {_plain(title)}", "",
                  f"{source}, {published[:10]}, score {score:.2f}: <{link}>", "",
                  *([f"*Why:* {_plain(reason[0])}", ""] if reason else []),
                  _plain(_preview(body)), ""]
    if errors:
        lines += ["---", "", "Problems during this run:", ""]
        lines += [f"- {_plain(e)}" for e in errors] + [""]
    return "\n".join(lines)
