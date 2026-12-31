"""Project tracker website. TRACKER.md is the only record of ticket status.

python build_tracker.py          rebuild tracker.html (read-only copy to share)
python build_tracker.py --serve  open http://localhost:8765 and change statuses there
"""
import datetime
import json
import re
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
MD = ROOT / "TRACKER.md"
PORT = 8765
MARKS = {"todo": "⬜", "doing": "🟨", "done": "✅", "blocked": "⛔"}


def cells(line):
    return [x.strip() for x in line.strip().strip("|").split("|")]


def load():
    info = json.loads((ROOT / "ticket_info.json").read_text(encoding="utf-8"))
    tickets, log, phase = [], [], ""
    for line in MD.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            phase = line[3:].strip()
        elif line.startswith("|"):
            c = cells(line)
            if re.fullmatch(r"T\d+", c[0]):
                status = next(k for k, v in MARKS.items() if c[5].startswith(v))
                what, why = info.get(c[0], ["", ""])
                tickets.append(dict(id=c[0], batch=c[1], title=c[2].replace("`", ""),
                                    needs=re.findall(r"T\d+", c[3]), when=c[4].replace("`", ""),
                                    status=status, phase=phase, what=what, why=why))
            elif phase == "Log" and re.match(r"\d", c[0]):
                log.append(c)
    return tickets, log


def set_status(tid, status):
    """Write one status change to TRACKER.md. Returns an error message or None."""
    tickets = {t["id"]: t for t in load()[0]}
    if tid not in tickets or status not in MARKS:
        return "Unknown ticket or status."
    ticket = tickets[tid]
    if ticket["status"] == status:
        return None
    waiting = [n for n in ticket["needs"] if tickets[n]["status"] != "done"]
    if waiting and status in ("doing", "done"):
        return f"{tid} is locked. Finish {', '.join(waiting)} first."
    if ticket["status"] == "done":
        used = [t["id"] for t in tickets.values() if tid in t["needs"] and t["status"] in ("doing", "done")]
        if used:
            return f"Reopen {', '.join(used)} first, because they depend on {tid}."

    today = datetime.date.today().isoformat()
    lines = MD.read_text(encoding="utf-8").rstrip().split("\n")
    for i, line in enumerate(lines):
        if line.startswith("|") and cells(line)[0] == tid:
            c = cells(line)
            c[5] = MARKS[status] + (f" {today}" if status == "done" else "")
            lines[i] = "| " + " | ".join(c) + " |"
    lines.append(f"| {today} | {tid} | {status} |")
    ticket["status"] = status

    # keep the Progress table and "Next up" line in step
    ready = [t for t in tickets.values() if t["status"] in ("todo", "doing")
             and all(tickets[n]["status"] == "done" for n in t["needs"])]
    for i, line in enumerate(lines):
        row = re.match(r"\| (?:(\d)\. [^|]+|\*\*All\*\* )\|", line)
        if row:
            group = [t for t in tickets.values() if not row[1] or t["phase"].startswith(f"Phase {row[1]}:")]
            done = sum(t["status"] == "done" for t in group)
            c = cells(line)
            c[1:] = [str(done), str(len(group))] if row[1] else [f"**{done}**", f"**{len(group)}**"]
            lines[i] = "| " + " | ".join(c) + " |"
        elif line.startswith("**Next up:**"):
            lines[i] = "**Next up:** " + (", ".join(t["id"] for t in ready) or "nothing")
    MD.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return None


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Morning Insights Agent</title>
<style>
:root{--text:#1f2430;--mute:#5f6675;--accent:#44507a;--glass:#ffffffa6;--edge:#1f243017;--shadow:0 1px 2px #1f24300a,0 8px 24px #1f24300d;
--bg:linear-gradient(160deg,#eef0f5,#e8ecf3 45%,#eeebf2);--solid:#fff}
[data-theme=dark]{color-scheme:dark;--text:#e6e8ee;--mute:#9aa1b1;--accent:#a9b5e0;--glass:#ffffff0a;--edge:#ffffff17;--shadow:0 8px 24px #0004;
--bg:linear-gradient(160deg,#14161c,#171a23 45%,#19171f);--solid:#1d2029}
*{box-sizing:border-box}html{background:var(--bg) fixed}
body{margin:0 auto;max-width:1240px;padding:40px 28px;color:var(--text);font:15px/1.6 "Segoe UI Variable Text","Segoe UI",system-ui,sans-serif}
.glass,.prose{background:var(--glass);border:1px solid var(--edge);box-shadow:var(--shadow);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
header{padding:0 0 22px;border-bottom:1px solid var(--edge);animation:fade .4s both}
h1{margin:0;font-size:28px;font-weight:600;letter-spacing:-.02em}
h2{margin:32px 0 10px;font-size:12px;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--mute)}
h3{margin:0 0 10px;font-size:13px;font-weight:600}small{color:var(--mute);display:block;font-size:12.5px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px}
.cards>div{display:flex;flex-direction:column}.prose{border-radius:10px;padding:4px 20px;flex:1}
#sum{margin:16px 0 6px}
progress{display:block;width:100%;height:6px;border:0;border-radius:3px;overflow:hidden;background:var(--edge);-webkit-appearance:none;appearance:none}
progress::-webkit-progress-bar{background:var(--edge)}
progress::-webkit-progress-value{background:var(--accent);transition:width .5s}
progress::-moz-progress-bar{background:var(--accent)}
nav{display:flex;flex-wrap:wrap;gap:6px;margin:16px 0}
button{font:inherit;color:inherit;background:var(--glass);border:1px solid var(--edge);border-radius:6px;padding:5px 12px;cursor:pointer;transition:border-color .15s,box-shadow .15s,background .15s}
button:hover:not(:disabled){border-color:var(--accent);box-shadow:var(--shadow)}
button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
button[aria-pressed=true]{background:var(--accent);border-color:var(--accent);color:var(--solid)}
button:disabled{opacity:.4;cursor:not-allowed}
#board{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px;align-items:start}
.col{--tint:#8a9bbd;max-height:75vh;overflow-y:auto;border-radius:10px;padding:12px;border-top:2px solid var(--tint);animation:fade .3s both}
.col.doing{--tint:#bfa06a}.col.locked{--tint:#9a96a8}.col.blocked{--tint:#b57d7d}.col.done{--tint:#7fa38c}
.card{display:block;width:100%;text-align:left;margin-bottom:8px;padding:10px 12px;border-radius:8px;background:var(--solid);font-size:14px;line-height:1.45}
.card.locked{background:transparent;color:var(--mute)}
.card b{display:block;font-size:11.5px;font-weight:600;letter-spacing:.05em;color:var(--accent)}
dialog{background:var(--solid);color:var(--text);border:1px solid var(--edge);box-shadow:0 24px 60px #0004;border-radius:12px;width:min(560px,92vw);padding:26px}
dialog[open]{animation:fade .2s both}
dialog::backdrop{background:#14161c66;backdrop-filter:blur(3px)}
dialog h3{font-size:17px}dialog h4{margin:16px 0 2px;font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}dialog p{margin:0}
#msg{color:var(--accent);min-height:1.5em}
#log{border-radius:10px;padding:12px 16px}
@keyframes fade{from{opacity:0;translate:0 6px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
header{display:flex;justify-content:space-between;align-items:center;gap:16px}
#theme,#theme:hover:not(:disabled){background:none;border:0;box-shadow:none;padding:4px;font-size:24px;line-height:1}
/* neon */
:root{--accent:#6a1fe0;--n1:#00a8c6;--n2:#d81b9c;--glow:5px}
[data-theme=dark]{--accent:#4df3ff;--n1:#4df3ff;--n2:#ff4fd8;--glow:14px;--solid:#10121c;--glass:#ffffff08;
--bg:radial-gradient(circle at 12% 0%,#2a0f3d,transparent 45%),radial-gradient(circle at 90% 20%,#06303d,transparent 45%),#090a10}
h1{color:var(--accent);text-shadow:0 0 var(--glow) color-mix(in srgb,var(--accent) 45%,transparent)}
h2{color:var(--n2)}
header{border-bottom:2px solid;border-image:linear-gradient(90deg,var(--n1),var(--n2),transparent) 1}
.prose,.col,#log{border-color:color-mix(in srgb,var(--n1) 40%,transparent);box-shadow:0 0 var(--glow) color-mix(in srgb,var(--n1) 22%,transparent)}
.col{--tint:var(--n1);border-color:var(--tint);box-shadow:0 0 var(--glow) color-mix(in srgb,var(--tint) 35%,transparent)}
.col.doing{--tint:#f59e0b}.col.locked{--tint:#9d5cff}.col.blocked{--tint:#ff2d6f}.col.done{--tint:#10c878}
.col h3{color:color-mix(in srgb,var(--tint) 65%,#000)}
[data-theme=dark] .col h3{color:var(--tint)}
.card{border-color:color-mix(in srgb,var(--tint) 45%,transparent)}
.card:hover:not(:disabled),nav button:hover:not(:disabled){border-color:var(--tint,var(--n1));box-shadow:0 0 var(--glow) var(--tint,var(--n1))}
button[aria-pressed=true]{box-shadow:0 0 var(--glow) var(--accent)}
progress::-webkit-progress-value{background:linear-gradient(90deg,var(--n1),var(--n2));box-shadow:0 0 var(--glow) var(--n1)}
dialog{border-color:var(--n1);box-shadow:0 0 calc(var(--glow)*2) color-mix(in srgb,var(--n1) 55%,transparent)}
[data-theme=dark] h1{text-shadow:0 0 6px var(--accent),0 0 22px var(--accent),0 0 42px var(--n2)}
[data-theme=dark] h2,[data-theme=dark] .col h3,[data-theme=dark] .card b{text-shadow:0 0 8px currentColor}
</style>
<script>
// saved choice first, otherwise follow the system setting
let theme;try{theme=localStorage.getItem("theme")}catch(e){}
document.documentElement.dataset.theme=theme||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light");
</script></head><body>
<header><div><h1>Morning Insights Agent</h1>
<small>An AI helper that writes you a short news report every morning.</small></div><button id="theme" type="button"></button></header>

<div class="cards">
<div><h2>The problem</h2>
<div class="prose"><p>New research papers, blog posts and discussions appear every day. Reading them all is impossible.
It is hard to tell what is truly new, what connects to things you read before, and what is worth your time.</p></div></div>

<div><h2>The solution</h2>
<div class="prose"><p>An agent that does the first round of reading for you:</p>
<ol><li><b>Collects</b> new items from places you trust.</li>
<li><b>Picks</b> the ones that matter to you.</li>
<li><b>Pulls out</b> the key points and checks their quotes against the source.</li>
<li><b>Writes</b> a short report in a style you like.</li>
<li><b>Learns</b> from your thumbs up, thumbs down and notes.</li></ol>
<p>It is built mostly on open-source tools and can run on your own computer (Ollama) or use online models (OpenRouter).</p></div></div>
</div>

<h2>The tracker</h2>
<div class="prose"><p>The project is split into small tasks called <b>tickets</b>. Click a ticket to see what it does.
A <b>locked</b> ticket needs other tickets finished first. It unlocks when they are all marked done.</p></div>
<small id="mode"></small>
<div id="sum"></div><progress id="bar"></progress>
<nav id="nav"></nav><div id="board"></div>
<h2>History</h2><div id="log" class="glass"></div>
<dialog id="box"></dialog>

<script>
let tickets=__TICKETS__, log=__LOG__, phase="All";
const live=location.protocol.startsWith("http");
const $=id=>document.getElementById(id);
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text)e.textContent=text;if(cls)e.className=cls;return e};
const get=id=>tickets.find(t=>t.id===id);
const waiting=t=>t.needs.filter(n=>get(n).status!=="done");
const column=t=>t.status==="done"||t.status==="blocked"?t.status:waiting(t).length?"locked":t.status;
const cols={todo:"Ready to start",doing:"In progress",locked:"Locked",blocked:"Blocked",done:"Done"};
const names={todo:"To do",doing:"In progress",done:"Done",blocked:"Blocked"};

function draw(){
  const done=tickets.filter(t=>t.status==="done").length;
  $("sum").textContent=done+" of "+tickets.length+" tickets done";
  $("bar").max=tickets.length;$("bar").value=done;
  $("nav").replaceChildren(...["All",...new Set(tickets.map(t=>t.phase))].map(p=>{
    const b=el("button",p);b.setAttribute("aria-pressed",p===phase);b.onclick=()=>{phase=p;draw()};return b}));
  $("board").replaceChildren(...Object.entries(cols).map(([key,name])=>{
    const list=tickets.filter(t=>column(t)===key&&(phase==="All"||t.phase===phase));
    const s=el("section",null,"col glass "+key);s.append(el("h3",name+" ("+list.length+")"));
    for(const t of list){
      const a=el("button",null,"card"+(key==="locked"?" locked":""));
      a.append(el("b",t.id),document.createTextNode(t.title));
      a.append(el("small",key==="locked"?"Waiting for "+waiting(t).join(", "):"Batch "+t.batch));
      a.onclick=()=>open_(t.id);s.append(a)}
    return s}));
  $("log").replaceChildren(...(log.length?log.slice().reverse().map(r=>el("div",r[0]+"  "+r[1]+" → "+(names[r[2]]||r[2]))):[el("small","Nothing yet.")]));
}

function open_(id,message){
  const t=get(id),box=$("box"),w=waiting(t);
  const part=(h,text)=>[el("h4",h),el("p",text)];
  const label=n=>n+" "+get(n).title+(get(n).status==="done"?" (done)":"");
  const unlocks=tickets.filter(x=>x.needs.includes(id)).map(x=>x.id);
  const nav=el("nav");
  for(const [key,name] of Object.entries(names)){
    const b=el("button",name);b.setAttribute("aria-pressed",t.status===key);
    b.disabled=!live||(w.length>0&&(key==="doing"||key==="done"));
    b.onclick=()=>change(id,key);nav.append(b)}
  const close=el("button","Close");close.onclick=()=>box.close();
  box.replaceChildren(el("h3",t.id+": "+t.title),el("small",t.phase+" · Batch "+t.batch),
    ...part("What it does",t.what),...part("Why it matters",t.why),...part("Done when",t.when),
    ...part("Needs first",t.needs.map(label).join("; ")||"Nothing. It can start any time."),
    ...part("Unlocks",unlocks.map(label).join("; ")||"Nothing else waits on it."),
    el("h4",w.length?"Locked until "+w.join(", ")+" is done":"Set status"),nav,el("p",message||""),close);
  box.lastChild.previousSibling.id="msg";
  if(!box.open)box.showModal();
}

async function change(id,status){
  try{
    const r=await fetch("/status",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id,status})});
    const d=await r.json();tickets=d.tickets;log=d.log;draw();open_(id,d.error||"Saved.");
  }catch(e){open_(id,"Not saved. Is the tracker server still running?")}
}

$("mode").textContent=live?"Changes are saved to TRACKER.md.":"Read-only copy. To mark tickets, run: python build_tracker.py --serve";
const root=document.documentElement;
const label=()=>{const dark=root.dataset.theme==="dark",name="Switch to "+(dark?"light":"dark")+" mode";
  $("theme").textContent=dark?"☀️":"🌙";$("theme").title=name;$("theme").setAttribute("aria-label",name)};
$("theme").onclick=()=>{root.dataset.theme=root.dataset.theme==="dark"?"light":"dark";
  try{localStorage.setItem("theme",root.dataset.theme)}catch(e){}label()};
label();
draw();
</script></body></html>"""


def render():
    tickets, log = load()
    data = lambda x: json.dumps(x).replace("<", "\\u003c")
    return PAGE.replace("__TICKETS__", data(tickets)).replace("__LOG__", data(log))


def build():
    (ROOT / "tracker.html").write_text(render(), encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, kind, body):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        # rejects requests that reach this server under another site's name
        return self.headers.get("Host") in (f"localhost:{PORT}", f"127.0.0.1:{PORT}")

    def do_GET(self):
        if not self.local() or self.path != "/":
            return self.reply(404, "text/plain", b"Not found")
        self.reply(200, "text/html", render().encode())

    def do_POST(self):
        if not self.local() or self.path != "/status" or self.headers.get("Content-Type") != "application/json":
            return self.reply(404, "text/plain", b"Not found")
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        error = set_status(req.get("id"), req.get("status"))
        build()
        tickets, log = load()
        self.reply(200, "application/json", json.dumps(dict(error=error, tickets=tickets, log=log)).encode())


if __name__ == "__main__":
    build()
    if "--serve" in sys.argv:
        server = HTTPServer(("127.0.0.1", PORT), Handler)
        print(f"Tracker running at http://localhost:{PORT} (Ctrl+C to stop)")
        webbrowser.open(f"http://localhost:{PORT}")
        server.serve_forever()
    else:
        print("tracker.html rebuilt")
