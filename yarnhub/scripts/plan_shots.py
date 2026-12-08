#!/usr/bin/env python3
"""The shot plan, timed to the voice-over and checked against the reference films' rhythm (yarnhub skill).

    python3 plan_shots.py PROJECT --draft [--pace land|jets|ships|pooled|trailer|short] [--force]
        -> plan/shot_list.json: cut points in the pace's shot-length mix (each on a phrase or a word of
           plan/words.json), every shot's type, move, subject, what and feel left as "TODO" for the director's pass
    python3 plan_shots.py PROJECT [--allow-todo]
        -> plan/shots.json (times and frames), plan/events.json, plan/lines.json, plan/cards.json,
           plan/beat_plan.json (for the cinematic skill's bgm_beats.py), plan/SHOTS.md, and film.json's
           frames / length; then the rhythm table: IN or OUT against the pace, and the problems to fix

plan/shot_list.json is the one file the director edits (format and a worked example: references/shots.md,
assets/example/shot_list.json):
    {"title", "kind", "theatre", "pace", "fps": 25, "lead": 0.12, "end": seconds,
     "shots":  [{"name": "A01", "key": ..., "type", "move", "subject", "what", "feel", + options}],
     "events": [{"kind": "fire", "key": ..., "gun": "tiger", "target": "is2", "shell": "A08"}],
     "lines":  [{"key": ..., "speaker": "tiger.commander", "native": "Feuer!", "en": "FIRE!", "file": "audio/lines/..."}],
     "cards":  [{"kind": "slug" | "name" | "spec" | "say" | "label" | "optic" | "photo", "key" or "shot": ..., ...}]}
A key is a word of the narration ("Tiger"), a few words ("the first round"), a word with its time when it is said
more than once ("fires@31.2"), or plain seconds (12.4: a cut inside a pause, where the action plays on sound alone).
A shot keyed to a word cuts 0.12 s before it. Events, lines and cards land on the key itself, plus "offset"
(a shot takes "offset" too: seconds added to where its cut would fall).
The run stops (exit 2) while any "TODO" is left, unless --allow-todo, and build.py refuses such a plan.
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from yhstyle import config, timing  # noqa: E402

CARD_DUR = dict(slug=4.6, name=4.2, spec=5.0, photo=7.0, say=1.6, label=3.0)      # ESTIMATE: seconds on screen


def jload(p, default=None):
    return json.load(open(p)) if os.path.exists(p) else default


def audio_len(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True).stdout.strip()
    try:
        return float(r)
    except ValueError:
        return None


def named(x):
    """A subject, a point or a world point, as text."""
    return "(" + ", ".join(f"{float(v):g}" for v in x) + ")" if isinstance(x, (list, tuple)) else str(x)


def room_for(lines, words):
    """Where each character line talks over the narrator: [(line, the words it covers, the pause it needs in
    seconds, the word that pause follows, the pause the reading has there)]. A line is heard in a pause: the mix
    refuses one that is not, so the place to find out is here, before anything is built on the reading."""
    out = []
    gaps = [(a["t1"], b["t0"], a["w"]) for a, b in zip(words, words[1:])]
    for ln in lines:
        over = [w["w"] for w in words if w["t0"] < ln["t1"] - 0.03 and w["t1"] > ln["t0"] + 0.03]
        if not over:
            continue
        need = (ln["t1"] - ln["t0"]) + 0.3                       # the line, with a breath either side of it
        t = ln["t0"]
        g = min(gaps, key=lambda g: 0.0 if g[0] <= t <= g[1] else min(abs(t - g[0]), abs(t - g[1]))) if gaps else None
        out.append((ln, " ".join(over), need, g[2] if g else "", (g[1] - g[0]) if g else 0.0))
    return out


def has_todo(x):
    if isinstance(x, dict):
        return any(has_todo(v) for v in x.values())
    if isinstance(x, (list, tuple)):
        return any(has_todo(v) for v in x)
    return isinstance(x, str) and "TODO" in x


def do_draft(root, film, words, a):
    out = os.path.join(root, "plan", "shot_list.json")
    if os.path.exists(out) and not a.force:
        raise SystemExit(f"{out} exists: edit it, or pass --force to draft it again (your edits would be lost)")
    pace = config.pace_for(film.get("kind", "sequence"), film.get("theatre"), a.pace or film.get("pace"))
    length = float(film.get("length") or 0) or (words[-1]["t1"] + 0.8)
    cuts = timing.draft(words, pace, length)
    shots = [dict(name=c["name"], key=c["key"], type="TODO", move="TODO", subject="TODO", what="TODO", feel="TODO",
                  said=c["said"]) for c in cuts]
    plan = dict(title=film.get("title", ""), kind=film.get("kind", "sequence"), theatre=film.get("theatre", "land"),
                pace=pace["name"], fps=film.get("fps", config.FPS), lead=config.LEAD, end=round(length, 2),
                subjects={"TODO": "each thing a camera frames, by the name its SUBJ_ empty carries in the scene"},
                shots=shots, events=[], lines=[],
                cards=[dict(kind="slug", key=0.35, lines=["TODO DATE", "TODO PLACE"])])
    json.dump(plan, open(out, "w"), indent=1, ensure_ascii=False)
    timed, _ = timing.resolve(plan, words, plan["fps"])
    m, rows, _ = timing.rhythm(timed, pace, words, plan["kind"])
    print(f"drafted {out}: {len(shots)} shots over {length:.1f} s in the {pace['name']} pace "
          f"(average {m['asl']:.2f} s, median {m['median']:.2f} s)")
    table(rows)
    print("Now the director's pass: give every shot its type, move, subject, what and feel (references/shots.md), "
          "move cuts where the picture needs them, add the events, lines and cards, then run plan_shots.py again.")


def table(rows):
    w = max(len(r[1]) for r in rows)
    for st, name, val, ref in rows:
        print(f"  {st:3s}  {name:{w}s}  {val:>12}   reference {ref}")


def when(item, words, shots_by, what):
    """Start time of an event, line or card: its "t", its "key" (plus "offset"), or the start of its "shot"."""
    off = float(item.get("offset", 0.0))
    if "t" in item:
        return float(item["t"]) + off
    if "key" in item:
        return timing.find(words, item["key"])[0] + off
    if "shot" in item:
        if item["shot"] not in shots_by:
            raise SystemExit(f"{what}: shot {item['shot']!r} is not in the plan")
        return shots_by[item["shot"]]["t0"] + off
    raise SystemExit(f"{what} needs a \"key\", a \"t\" or a \"shot\": {json.dumps(item)[:120]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--pace")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--allow-todo", action="store_true", help="time and check a plan that still has TODO fields")
    a = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(a.project))
    film = jload(os.path.join(root, "film.json"), {})
    words = jload(os.path.join(root, "plan", "words.json"), [])
    if a.draft:
        if not words:
            raise SystemExit("no plan/words.json: run transcribe.py on the voice-over first (audio first)")
        return do_draft(root, film, words, a)
    plan = jload(os.path.join(root, "plan", "shot_list.json"))
    if not plan:
        raise SystemExit("no plan/shot_list.json: run plan_shots.py PROJECT --draft, or write it (references/shots.md)")
    fps = float(plan.get("fps", film.get("fps", config.FPS)))
    rate_note = None
    if film.get("route") == "ai" and film.get("fps") and abs(fps - float(film["fps"])) > 1e-6:
        rate_note = (f"the plan says {fps:g} fps; this is an AI-route film at {float(film['fps']):g} fps, the clips' own "
                     "rate, so it is planned at that (film.json \"fps\" changes it if the generator's differs)")
        fps = float(film["fps"])                          # no frame repeated or blended across a cut
    kind = plan.get("kind", film.get("kind", "sequence"))
    pace = config.pace_for(kind, plan.get("theatre", film.get("theatre")), a.pace or plan.get("pace"))
    try:
        shots, end = timing.resolve(plan, words, fps)
    except ValueError as e:
        raise SystemExit(f"plan_shots: {e}")
    by = {s["name"]: s for s in shots}
    if len(by) != len(shots):
        raise SystemExit("two shots share a name")
    problems = []

    # ---- events (shots fired, hits): what the build keys and the sound cues follow
    events = []
    for e in plan.get("events", []):
        t = when(e, words, by, "event")
        d = dict(e, t=round(t, 3), f=int(round(t * fps)) + 1)
        d.pop("key", None)
        if e.get("shell") and e["shell"] not in by:
            problems.append(f"event at {t:.2f} s: its shell shot {e['shell']!r} is not in the plan")
        events.append(d)
    events.sort(key=lambda e: e["t"])

    # ---- character lines: short, in the character's own language, with an English caption
    lines = []
    for k, ln in enumerate(plan.get("lines", [])):
        t = when(ln, words, by, "line")
        dur = None
        if ln.get("file") and os.path.exists(os.path.join(root, ln["file"])):
            dur = audio_len(os.path.join(root, ln["file"]))
        if dur is None:
            dur = 0.45 + 0.33 * len(str(ln.get("native", ln.get("en", ""))).split())      # until it is recorded
        d = dict(ln, id=ln.get("id", f"L{k + 1:02d}"), t0=round(t, 3), t1=round(t + dur, 3), recorded=bool(
            ln.get("file") and os.path.exists(os.path.join(root, ln["file"]))))
        d.pop("key", None)
        n = len(str(ln.get("en", "")).split())
        if not 1 <= n <= 6:
            problems.append(f"line {d['id']} caption {ln.get('en')!r}: {n} words (the captions run one to six)")
        lines.append(d)
    lines.sort(key=lambda x: x["t0"])
    crowded = room_for(lines, words)

    # ---- cards: the graphics kit (references/graphics.md). A line gets its "say" caption and a pov shot its optic
    # unless the plan already has one.
    cards = []
    for c in plan.get("cards", []):
        t0 = when(c, words, by, f"card {c.get('kind')}")
        if c.get("kind") in ("optic", "label") and "shot" in c and "dur" not in c and "to" not in c:
            t1 = by[c["shot"]]["t1"]
        elif "to" in c:
            t1 = timing.find(words, c["to"])[0]
        else:
            t1 = t0 + float(c.get("dur", CARD_DUR.get(c.get("kind"), 3.0)))
        t1 = min(t1, end)
        if c.get("kind") != "slug" and not c.get("cross"):             # a card belongs to the shot it starts on
            own = next((s for s in shots if s["t0"] - 1e-6 <= t0 < s["t1"]), None)
            if own and t1 > own["t1"]:
                t1 = own["t1"]
                if c.get("kind") in ("name", "spec", "photo") and t1 - t0 < 2.0:
                    problems.append(f"{c['kind']} card at {t0:.1f} s has {t1 - t0:.1f} s before the cut at "
                                    f"{own['t1']:.1f} s: start it earlier, lengthen the shot, or give it \"cross\": true")
        d = dict(c, t0=round(t0, 3), t1=round(t1, 3))
        d.pop("key", None)
        cards.append(d)
    said = {c.get("line") for c in cards if c.get("kind") == "say"}
    for ln in lines:
        if ln["id"] not in said and ln.get("caption", True) and ln.get("en"):
            t1 = max(ln["t1"], ln["t0"] + 1.2)
            own = next((s for s in shots if s["t0"] - 1e-6 <= ln["t0"] < s["t1"]), None)
            if own and t1 > own["t1"]:
                t1 = own["t1"]
                if t1 - ln["t0"] < 0.7:
                    problems.append(f"line {ln['id']} starts {t1 - ln['t0']:.2f} s before the cut at {own['t1']:.2f} s: "
                                    "its caption has no time to be read; move the line or the cut")
            cards.append(dict(kind="say", line=ln["id"], text=str(ln["en"]).upper(), speaker=ln.get("speaker"),
                              side=ln.get("side", "auto"), t0=ln["t0"], t1=round(t1, 3),
                              **{k: ln[k] for k in ("x", "y") if k in ln}))      # a caption placed by hand
    optics = {c.get("shot") for c in cards if c.get("kind") == "optic"}
    for s in shots:
        if s.get("type") == "pov" and s["name"] not in optics:
            cards.append(dict(kind="optic", shot=s["name"], optic=s.get("optic", "sight"), t0=s["t0"], t1=s["t1"]))
    for c in cards:
        c["f0"], c["f1"] = int(round(c["t0"] * fps)) + 1, max(int(round(c["t0"] * fps)) + 1, int(round(c["t1"] * fps)))
        if c["kind"] == "say" and not 1 <= len(str(c.get("text", "")).split()) <= 6:
            problems.append(f"caption {c.get('text')!r}: one to six words")
        if c["kind"] in ("name", "photo") and not c.get("credit") and (c.get("portrait") or c.get("image")):
            problems.append(f"{c['kind']} card at {c['t0']:.1f} s: its photograph needs a \"credit\" (who holds it and "
                            "the licence), as assets/CREDITS.md has it")
    cards.sort(key=lambda c: (c["t0"], c["kind"]))
    if kind in ("film", "sequence") and not any(c["kind"] == "slug" and c["t0"] < 2.5 for c in cards):
        problems.append("no date-and-place slug in the first seconds: the films type one on over the first image")
    if kind == "film" and sum(1 for c in cards if c["kind"] == "name") < 2:
        problems.append("fewer than two name cards: both sides get a named person, with the same care")

    m, rows, probs = timing.rhythm(shots, pace, words, kind)
    problems = probs + problems
    P = os.path.join(root, "plan")
    json.dump(shots, open(os.path.join(P, "shots.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(events, open(os.path.join(P, "events.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(lines, open(os.path.join(P, "lines.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(cards, open(os.path.join(P, "cards.json"), "w"), indent=1, ensure_ascii=False)
    json.dump([dict(name=s["name"], t0=s["t0"], t1=s["t1"], whip_in=False,
                    note=dict(move=f"{s.get('type')} / {s.get('move')}", feel=s.get("feel", ""))) for s in shots],
              open(os.path.join(P, "beat_plan.json"), "w"), indent=1, ensure_ascii=False)
    frames = shots[-1]["f1"]
    film.update(frames=frames, fps=int(fps) if fps == int(fps) else fps, length=round(frames / fps, 3))
    json.dump(film, open(os.path.join(root, "film.json"), "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(P, "SHOTS.md"), "w") as f:
        f.write(f"# {plan.get('title', film.get('title', 'Film'))}: shot plan\n\n{len(shots)} shots, {frames} frames at "
                f"{fps:g} fps ({frames / fps:.2f} s), {pace['name']} pace. Hard cuts only.\n\n"
                "| Shot | Time (s) | Len | Type | Move | Subject | What | Feel | Line |\n|---|---|---|---|---|---|---|---|---|\n")
        for s in shots:
            f.write(f"| {s['name']} | {s['t0']:.2f}-{s['t1']:.2f} | {s['dur']:.2f} | {s.get('type', '')} | "
                    f"{s.get('move', '')} | {s.get('subject', '')} | {s.get('what', '')} | {s.get('feel', '')} | "
                    f"{s.get('said', '')} |\n")
        f.write("\n## Rhythm against the reference\n\n| | Measure | This plan | Reference |\n|---|---|---|---|\n")
        for st, name, val, ref in rows:
            f.write(f"| {st} | {name} | {val} | {ref} |\n")
        if events:
            f.write("\n## Events\n\n" + "\n".join(f"- {e['t']:.2f} s: {e.get('kind')} "
                    f"{e.get('gun', '')}{' at ' + named(e.get('target') or e.get('at')) if (e.get('target') or e.get('at')) else ''}"
                    for e in events) + "\n")
        if lines:
            f.write("\n## Character lines\n\n" + "\n".join(
                f"- {x['t0']:.2f} s {x.get('speaker', '')}: \"{x.get('native', '')}\" -> {str(x.get('en', '')).upper()}"
                + ("" if x["recorded"] else " (not recorded yet)")
                + next((f" (over the narration: needs {need:.1f} s after \"{after}\")"
                        for ln, _o, need, after, _g in crowded if ln is x), "") for x in lines) + "\n")
    print(f"{len(shots)} shots, {frames} frames at {fps:g} fps ({frames / fps:.2f} s), {pace['name']} pace; "
          f"{len(events)} events, {len(lines)} lines, {len(cards)} cards")
    if rate_note:
        print("note: " + rate_note)
    table(rows)
    outs = [r[1] for r in rows if r[0] == "OUT"]
    print(("OUT: " + ", ".join(outs) + " (a question to look at: a short sequence can sit outside one band on "
           "purpose, several together mean the rhythm is off)") if outs else "rhythm inside the reference on every measure")
    for p in problems:
        print("FIX  " + p)
    for ln, over, need, after, has in crowded:
        print(f"ROOM line {ln['id']} (\"{ln.get('native', ln.get('en', ''))}\", {ln['t1'] - ln['t0']:.1f} s at "
              f"{ln['t0']:.2f} s) is spoken over the narrator's \"{over}\": it needs a pause of {need:.1f} s after "
              f"\"{after}\" (this reading has {has:.2f} s there)")
    if crowded:
        print(f"{len(crowded)} line(s) talk over the narrator, and the mix refuses that. Move each into a pause the "
              "reading already has (its \"key\", \"t\" or \"offset\"), or tell the user the pauses to leave in the "
              "recording, then transcribe and plan again. A test reading rarely has them: plan on, and say so.")
    todo = has_todo(plan.get("shots")) or has_todo(plan.get("cards")) or has_todo(plan.get("lines"))
    if todo:
        n = sum(1 for s in plan["shots"] if has_todo(s))
        print(f"TODO left in {n} shot(s) or in the cards: the director's pass is not finished"
              + ("" if a.allow_todo else " (build.py refuses this plan)"))
    print(f"wrote plan/shots.json, events.json, lines.json, cards.json, beat_plan.json, SHOTS.md; film.json frames={frames}")
    if (todo and not a.allow_todo) or problems:
        sys.exit(2)


if __name__ == "__main__":
    main()
