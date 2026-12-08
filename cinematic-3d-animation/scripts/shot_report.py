"""The shot-by-shot camera report (Markdown), ready to turn into a doc: the moves used, the faults the camera check
found in the original and what fixed them, and one row per shot with its line, feeling, new move and lens next to
the original camera.

    python3 shot_report.py --plan camera_plan.json[@offset] ... --new qc_new.json ... --old qc_old.json ...
                           [--captions captions.json[@offset]] [--title "My film: camera report"] > report.md

--plan   the camera plans camrig.build writes (one per scene; @offset = where that scene starts in the film, s)
--new    check_cameras.py output for the new scenes;  --old  the same for the original scenes
--captions  a JSON list of {"start", "end", "text"} in seconds, to show each shot's line
Each shot's note=dict(move=..., feel=...) supplies the move and the feeling. Count the moves by type yourself and
add the moves table (assets/shot_report_template.md shows the layout).
"""
import json, sys

argv = sys.argv[1:]
plans, news, olds, caps, title = [], [], [], [], "Camera report"
i = 0
while i < len(argv):
    k, v = argv[i][2:], argv[i + 1]
    i += 2
    p, _, off = v.partition("@")
    if k == "plan":
        plans.append((p, float(off or 0)))
    elif k == "new":
        news.append(p)
    elif k == "old":
        olds.append(p)
    elif k == "captions":
        caps += [dict(c, start=c["start"] + float(off or 0), end=c["end"] + float(off or 0)) for c in json.load(open(p))]
    elif k == "title":
        title = v


def load(paths):
    out = {}
    for p in paths:
        for d in json.load(open(p)):
            out[d["name"]] = d
    return out


new, old = load(news), load(olds)


def size(qc):
    """Shot size from the height of the frame at the subject (metres; a person is about 1.7 m)."""
    h = qc.get("frame_h", -1)
    if h <= 0:
        return "?"
    return ("extreme close-up" if h < 0.32 else "close-up" if h < 0.6 else "medium close-up" if h < 0.95
            else "medium" if h < 1.6 else "full shot" if h < 2.6 else "wide" if h < 6 else "extreme wide")


def place(qc):
    x, y = qc.get("head_med", [-1, -1])
    if not (0 <= x <= 1 and 0 <= y <= 1):
        return "face out of frame"
    hpos = "centred" if abs(x - 0.5) < 0.06 else ("left of centre" if x < 0.5 else "right of centre")
    vpos = "high" if y < 0.3 else ("upper third" if y < 0.45 else "middle" if y < 0.6 else "low")
    return f"face {hpos}, {vpos}"


def moved(qc):
    t, turn = qc.get("travel", 0), qc.get("turn", 0)
    return "static" if t < 0.05 and turn < 2 else f"travels {t:.1f} m, turns {turn:.0f} deg"


def line(t0, t1):
    return " / ".join(c["text"] for c in caps if c["start"] < t1 - 0.05 and c["end"] > t0 + 0.05)


DESC = {"HEAD-OUT": "face out of frame on {} frames", "SUBJ-OUT": "subject out of frame on {} frames",
        "HEADROOM": "eyes jammed against the frame top on {} frames", "CAPTION": "face behind the captions on {} frames",
        "PAN": "a {} deg/frame pan (a jolt)", "JERK": "pan speed jumping {} deg/frame in one frame",
        "BUMP": "the camera position bumping ({})", "BLOCKED": "view blocked by {}", "INSIDE": "camera inside {}"}


def say(flag):
    k, _, v = flag.partition(" ")
    return DESC[k].format(v) if k in DESC else flag


rows = []
for p, off in plans:
    for sh in json.load(open(p)):
        name = sh["name"]
        t0, t1 = sh["t0"] + off, sh["t1"] + off
        o, n = old.get(name), new.get(name)
        lens = f"{sh['lens']:.0f}" + (f" to {sh['lens2']:.0f}" if sh.get("lens2") else "") + " mm"
        if sh.get("fstop"):
            lens += f", f/{sh['fstop']:g}"
        after = sh.get("note", {}).get("move", "")
        if n:
            after += f" ({size(n)}, {place(n)})"
        before = f"{o['lens'][0]:.0f} mm {size(o)}, {place(o)}, {moved(o)}" if o else "-"
        rows.append(dict(name=name, t=f"{t0:.2f}-{t1:.2f}", line=line(t0, t1), feel=sh.get("note", {}).get("feel", ""),
                         after=after, lens=lens, before=before, whip=sh.get("whip_in"), t0=t0))
rows.sort(key=lambda r: r["t0"])

md = [f"# {title}", "", "## What changed overall", "", "(Write the summary: what the original camera did, what the new "
      "camera work does and why. Add the moves table from the template.)", ""]
md += ["## Problems in the original camera work, now fixed", "",
       "A frame-by-frame camera check (`check_cameras.py`) ran on the original scenes and the new ones:", ""]
fixed = 0
for name in sorted(old):
    o = old[name]
    probs = [f for f in o.get("flags", []) if not (o.get("insert") and f.split()[0] in ("HEAD-OUT", "HEADROOM", "CAPTION"))]
    if not probs:
        continue
    now = new.get(name, {}).get("flags")
    fixed += 1
    md.append(f"- **{name}:** {'; '.join(say(f) for f in probs)}."
              + ("" if now is None else " Now: clean." if not now else f" Now: {'; '.join(say(f) for f in now)} (on purpose: say why)."))
if not fixed:
    md.append("- The check found no measurable faults in the original; the changes are about storytelling.")
md += ["", "## Shot by shot", "",
       "| Shot | Time (s) | Line | Feeling | New camera | Lens | Original camera |", "|---|---|---|---|---|---|---|"]
for r in rows:
    md.append(f"| {r['name']}{' (whip)' if r['whip'] else ''} | {r['t']} | {r['line']} | {r['feel']} | {r['after']} "
              f"| {r['lens']} | {r['before']} |")
print("\n".join(md))
