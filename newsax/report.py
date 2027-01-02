"""Writes the Markdown report."""
import re


def _plain(text):
    """Text from the web or a model, on one line and unable to form Markdown links or HTML."""
    return re.sub(r"([\\`*_\[\]<>#|])", r"\\\1", " ".join((text or "").split()))


def _link(url):
    return "<" + url.replace(" ", "%20").replace("<", "%3C").replace(">", "%3E") + ">"


def render(report, facts, articles, date, errors=()):
    """`articles` are (score, title, url, reason), best first. Sources are numbered in that order."""
    by_id = {f["id"]: f for f in facts}
    number = {url: n for n, (_, _, url, _) in enumerate(articles, 1)}

    def line(item, quotes):
        urls = dict.fromkeys(by_id[i]["url"] for i in item["ids"])
        cites = " ".join(f"[\\[{number[u]}\\]]({_link(u)})" for u in urls)
        out = [f"- {_plain(item['text'])} {cites}"]
        if quotes:
            quoted = dict.fromkeys(by_id[i]["quote"] for i in item["ids"])
            out += [f"  > \"{_plain(q)}\"\n" for q in quoted]
        return out

    lines = [f"# Morning report, {date}", ""]
    if not articles:
        lines += ["Nothing new that matches your topics.", ""]
    if report["summary"]:
        lines += ["## In short", ""]
        lines += [x for item in report["summary"] for x in line(item, False)] + [""]
    for section in report["sections"]:
        lines += [f"## {_plain(section['theme'])}", ""]
        lines += [x for item in section["lines"] for x in line(item, True)] + [""]
    if report.get("links"):
        lines += ["## Connects to earlier reports", ""]
        for item in report["links"]:
            before = item["earlier"]
            lines += line(item, False)
            lines += [f"  Related, from {before['date']}: {_plain(before['fact'])} "
                      f"[{_plain(before['title'])}]({_link(before['url'])})", ""]
    if articles:
        lines += ["## Sources", ""]
        lines += [f"{number[url]}. {_plain(title)} {_link(url)}" for _, title, url, _ in articles] + [""]
    if errors:
        lines += ["---", "", "Problems during this run:", ""]
        lines += [f"- {_plain(e)}" for e in errors] + [""]
    return "\n".join(lines)
