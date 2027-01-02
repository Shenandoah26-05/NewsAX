"""The latest report as a web page, served on this computer only."""
import base64
import hashlib
import json
from html import escape

from fastapi import FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .db import connect
from .feedback import current, react

STYLE = """
:root{--bg:#eef0f5;--card:#fff;--text:#1f2430;--mute:#5f6675;--accent:#5a1fd0;--edge:#1f243017;--glow:0 1px 10px #00a8c626}
[data-theme=dark]{color-scheme:dark;--bg:#0b0c13;--card:#12141f;--text:#e6e8ee;--mute:#9aa1b1;--accent:#4df3ff;--edge:#4df3ff33;--glow:0 0 16px #4df3ff22}
body{margin:0 auto;max-width:760px;padding:32px 20px;background:var(--bg);color:var(--text);font:16px/1.65 "Segoe UI",system-ui,sans-serif}
header{display:flex;justify-content:space-between;align-items:center;gap:12px}
h1{margin:0;font-size:26px;color:var(--accent)}h2{font-size:18px;margin:0 0 10px}small{color:var(--mute)}
section{background:var(--card);border:1px solid var(--edge);box-shadow:var(--glow);border-radius:12px;padding:20px 24px;margin:18px 0}
ul{padding-left:18px;margin:0}li{margin-bottom:12px}a{color:var(--accent)}
blockquote{margin:4px 0 0;padding-left:12px;border-left:2px solid var(--edge);color:var(--mute);font-size:14px}
ol{padding-left:22px;margin:0}
#theme{background:none;border:0;font-size:24px;cursor:pointer}
.react{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.react button,.note button{font:inherit;font-size:12.5px;color:var(--mute);background:none;border:1px solid var(--edge);border-radius:99px;padding:2px 10px;cursor:pointer}
.react button:hover,.note button:hover{border-color:var(--accent);color:var(--accent)}
.react button[aria-pressed=true]{background:var(--accent);border-color:var(--accent);color:var(--card);font-weight:600}
.note{margin-top:6px}.note textarea{display:block;box-sizing:border-box;width:100%;font:inherit;font-size:14px;color:var(--text);background:var(--bg);border:1px solid var(--edge);border-radius:8px;padding:8px;margin-bottom:6px}
.status{font-size:12.5px;color:var(--accent)}
"""
SCRIPT = """
const root=document.documentElement,button=document.getElementById("theme");
const show=t=>{root.dataset.theme=t;button.textContent=t==="dark"?"\\u2600\\ufe0f":"\\ud83c\\udf19";
  button.setAttribute("aria-label","Switch to "+(t==="dark"?"light":"dark")+" mode")};
let saved;try{saved=localStorage.getItem("theme")}catch(e){}
show(saved||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"));
button.onclick=()=>{show(root.dataset.theme==="dark"?"light":"dark");try{localStorage.setItem("theme",root.dataset.theme)}catch(e){}};
document.addEventListener("click",async event=>{
  const b=event.target.closest("button[data-kind]");if(!b)return;
  const li=b.closest("li"),box=li.querySelector(".note"),kind=b.dataset.kind;
  if(kind==="note"&&b.closest(".react")){box.hidden=!box.hidden;return}
  const status=li.querySelector(".status");
  try{
    const reply=await fetch("/feedback",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({report_id:Number(document.body.dataset.report),line_id:li.id,kind,note:kind==="note"?box.querySelector("textarea").value:""})});
    if(!reply.ok)throw new Error();
    const now=await reply.json();
    for(const x of li.querySelectorAll(".react button"))x.setAttribute("aria-pressed",String(x.dataset.kind in now));
    status.textContent="Saved";
  }catch(e){status.textContent="Not saved. Is the server still running?"}
});
"""
# only the script above may run, whatever ends up in the page
_HASH = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()
HEADERS = {"Content-Security-Policy": f"default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{_HASH}'; connect-src 'self'"}
BUTTONS = {"up": "Like", "down": "Dislike", "more": "More like this", "stop": "Stop showing this", "note": "Note"}


def _link(url, text):
    """A link for web addresses only; anything else is shown as plain text."""
    if not url.lower().startswith(("http://", "https://")):
        return escape(text)
    return f'<a href="{escape(url)}" rel="noreferrer noopener" target="_blank">{escape(text)}</a>'


def _buttons(reactions):
    buttons = "".join(f'<button type="button" data-kind="{k}" aria-pressed="{str(k in reactions).lower()}">{name}</button>'
                      for k, name in BUTTONS.items())
    return (f'<div class="react">{buttons}<span class="status" role="status"></span></div>'
            f'<div class="note" hidden><textarea rows="3" maxlength="2000" aria-label="Your note">{escape(reactions.get("note", ""))}</textarea>'
            f'<button type="button" data-kind="note">Save note</button></div>')


def render(report, created, report_id=0, reactions=None):
    """`report` is what the daily run saved. Every piece of text in it is escaped."""
    facts = {f["id"]: f for f in report["facts"]}
    number = {article[2]: n for n, article in enumerate(report["articles"], 1)}

    def line(item, quotes, after=""):
        urls = dict.fromkeys(facts[i]["url"] for i in item["ids"])
        cites = " ".join(_link(u, f"[{number[u]}]") for u in urls)
        shown = dict.fromkeys(facts[i]["quote"] for i in item["ids"]) if quotes else []
        return (f'<li id="{escape(item["id"])}">{escape(item["text"])} {cites}'
                + "".join(f"<blockquote>{escape(q)}</blockquote>" for q in shown) + after
                + _buttons((reactions or {}).get(item["id"], {})) + "</li>")

    def block(title, items, quotes):
        return f"<section><h2>{escape(title)}</h2><ul>{''.join(line(i, quotes) for i in items)}</ul></section>"

    parts = [block("In short", report["summary"], False)] if report["summary"] else []
    parts += [block(s["theme"], s["lines"], True) for s in report["sections"]]
    if report.get("links"):
        related = "".join(
            line(x, False, f'<blockquote>Related, from {escape(x["earlier"]["date"])}: {escape(x["earlier"]["fact"])} '
                           f'{_link(x["earlier"]["url"], x["earlier"]["title"])}</blockquote>')
            for x in report["links"])
        parts.append(f"<section><h2>Connects to earlier reports</h2><ul>{related}</ul></section>")
    if report["articles"]:
        sources = "".join(f"<li>{_link(url, title)}</li>" for _, title, url, _ in report["articles"])
        parts.append(f"<section><h2>Sources</h2><ol>{sources}</ol></section>")
    return page(created, "".join(parts) or "<section>Nothing new that matches your topics.</section>", report_id)


def page(subtitle, body, report_id=0):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>Morning report</title>'
            f"<style>{STYLE}</style></head><body data-report='{int(report_id)}'><header><div><h1>Morning report</h1><small>{escape(subtitle)}</small></div>"
            f'<button id="theme" type="button"></button></header>{body}<script>{SCRIPT}</script></body></html>')


class Reaction(BaseModel):
    report_id: int
    line_id: str
    kind: str
    note: str = ""


def create_app(config):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    # refuses requests that reach this computer under another site's name
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.get("/", response_class=HTMLResponse)
    def latest():
        db = connect(config["paths"]["database"])
        try:
            row = db.execute("SELECT body, date(created, 'localtime'), id FROM reports ORDER BY id DESC LIMIT 1").fetchone()
            reactions = current(db, row[2]) if row else {}
        finally:
            db.close()
        if not row:
            return HTMLResponse(page("No report yet", "<section>Run <code>python -m newsax run</code> first.</section>"),
                                headers=HEADERS)
        return HTMLResponse(render(json.loads(row[0]), row[1], row[2], reactions), headers=HEADERS)

    # a JSON body cannot be sent here by another website without permission this server never gives
    @app.post("/feedback")
    def feedback(reaction: Reaction):
        db = connect(config["paths"]["database"])
        try:
            return react(db, reaction.report_id, reaction.line_id, reaction.kind, reaction.note)
        except ValueError as e:
            raise HTTPException(400, str(e))
        finally:
            db.close()

    return app
