"""A small window that shows what the search is doing, in plain words.

  python live.py step "Checking 37 pairs against VizieR"
  python live.py win "Found why the pairs are new"
  python live.py hurdle "The Gaia archive is down"
  python live.py result "37 pairs left"
  python live.py tick "Star 5 of 37: in 29 catalogues, none about doubles"
  python live.py open          opens the window

Every note is added to data/progress.jsonl and data/live.html is rebuilt.
The page reloads itself every 4 seconds. Scripts can import note() too.
"""
import html
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
LOG = HERE / "data" / "progress.jsonl"
PAGE = HERE / "data" / "live.html"
LABEL = {"step": "Working on", "win": "Breakthrough", "hurdle": "Hurdle", "result": "Result"}
TICKS = HERE / "data" / "ticks.jsonl"      # the small steps inside the current job


def tick(text, done=None, total=None):
    """One small step of the running job, for the box at the top of the window."""
    TICKS.parent.mkdir(exist_ok=True)
    with TICKS.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": datetime.now().strftime("%H:%M:%S"), "text": text,
                            "done": done, "total": total}) + "\n")
    render()

COLOR = {"step": "#9c9c9c", "win": "#0aac23", "hurdle": "#f18a59", "result": "#338ced"}


def note(kind, text):
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": datetime.now().strftime("%H:%M"), "kind": kind, "text": text}) + "\n")
    if kind == "step":
        TICKS.write_text("", encoding="utf-8")          # a new job starts with an empty box
    render()


def render():
    notes = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()] if LOG.exists() else []
    now = next((n for n in reversed(notes) if n["kind"] == "step"), None)
    ticks = [json.loads(l) for l in TICKS.read_text(encoding="utf-8").splitlines() if l.strip()] if TICKS.exists() else []
    last = next((k for k in reversed(ticks) if k["total"]), None)
    bar = (f'<div class="bar"><i style="width:{100 * last["done"] / last["total"]:.0f}%"></i></div>'
           f'<small>{last["done"]} of {last["total"]}</small>') if last else ""
    feed = "".join(f'<div><span class="t">{k["t"]}</span>{html.escape(k["text"])}</div>'
                   for k in reversed(ticks[-14:]))
    items = "".join(
        f'<li><span class="t">{n["t"]}</span><span class="k" style="color:{COLOR[n["kind"]]}">'
        f'{LABEL[n["kind"]]}</span><p>{html.escape(n["text"])}</p></li>' for n in reversed(notes))
    PAGE.write_text(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="4"><title>Star search live</title><style>
body{{margin:0;background:#0b0b0b;color:#efefef;font:14px/1.45 system-ui,"Segoe UI",sans-serif}}
header{{position:sticky;top:0;background:#191919;padding:14px 16px;border-bottom:1px solid #383838}}
header small{{color:#9c9c9c;display:block;font-size:12px}}
header b{{font-size:16px;font-weight:600}}
.dot{{display:inline-block;width:8px;height:8px;border-radius:50%;background:#0aac23;margin-right:8px;
animation:p 1.4s infinite}}@keyframes p{{50%{{opacity:.25}}}}
ul{{list-style:none;margin:0;padding:6px 16px 30px}}
li{{padding:10px 0;border-bottom:1px solid #262626}}
.t{{color:#9c9c9c;font-size:12px;margin-right:8px;font-variant-numeric:tabular-nums}}
.k{{font-size:12px;font-weight:600}}p{{margin:3px 0 0}}
.bar{{height:6px;background:#383838;border-radius:3px;margin:10px 0 4px;overflow:hidden}}
.bar i{{display:block;height:100%;background:#338ced;border-radius:3px}}
.feed{{margin-top:8px;font-size:12.5px;color:#cfcfcf;max-height:230px;overflow:hidden}}
.feed div{{padding:3px 0;border-top:1px solid #262626}}.feed div:first-child{{color:#fff}}
h3{{margin:14px 16px 0;font-size:12px;color:#9c9c9c;font-weight:500}}
</style></head><body><header><small>Right now</small><b><span class="dot"></span>
{html.escape(now["text"]) if now else "Waiting"}</b>{bar}<div class="feed">{feed}</div></header>
<h3>The story so far</h3><ul>{items}</ul></body></html>""", encoding="utf-8")


def open_window():
    render()
    edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    subprocess.Popen([edge, f"--app={PAGE.as_uri()}", "--window-size=420,640", "--window-position=40,80"])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "open":
        open_window()
    elif len(sys.argv) == 3 and sys.argv[1] == "tick":
        tick(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] in LABEL:
        note(sys.argv[1], sys.argv[2])
    else:
        sys.exit(__doc__)
