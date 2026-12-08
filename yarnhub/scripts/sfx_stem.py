#!/usr/bin/env python3
"""The effects stem and its cue sheet, from recordings only (yarnhub skill; run with $PY -I).

    $PY -I $YH/scripts/sfx_stem.py PROJECT --draft     audio/sfx_cues.json: one cue for every keyed event (shot
                                                       fired, strike, fire, burst, blast) and one ambience bed a
                                                       place, each with "file": "TODO"
    $PY -I $YH/scripts/sfx_stem.py PROJECT             audio/sfx_stem.wav and out/sound_cues.md (the cue sheet)

The user's rule: premium, licensed recordings only, never a sound made in code. So this tool only places files, and
it refuses a cue without its file, its "source" (the library or recordist and the id) and its "licence": the three
things the cue sheet the user gets has to say. Take sounds from the user's library first; propose a download (file,
source, size) and wait for the OK. The recordings live in audio/sfx_licensed/. Check them first:
    python3 $CINE/scripts/sfx_check.py files audio/sfx_licensed

audio/sfx_cues.json is a list of cues (times are film seconds):
  {"t": 45.44, "what": "90 mm gun fires", "shot": "A15", "file": "audio/sfx_licensed/tank_cannon_03.wav",
   "source": "Library name, id 1234", "licence": "library licence, no credit needed",
   "db": -3, "pan": -0.2, "align": "attack" | "start", "from": 0.0, "to": 2.5, "far": 60, "fade_out": 0.4}
  {"t": 0.0, "t1": 69.7, "bed": true, "what": "city wind, distant guns", "file": ..., "db": -24, ...}
"db" is the cue's loudness against the narrator, however hot or quiet its file is: at 0 the sound's loudest 0.4 s
is as loud as he is while he speaks, at -6 it sits 6 dB under him (a bed: its steady level). A main gun in a pause
0, a strike -2, a burst -3, an engine bed -10, fire -16, the air of the place -22 are places to start (ESTIMATE);
under his words the mix takes the whole stem down a further 6 dB. "pan" -1 left to +1 right; "align": "attack" lands
the sound's attack on t (the default: library files carry lead silence), "start" its first sample; "from"/"to" take
a stretch of the file; "far" metres away: quieter and duller, and late by the speed of sound; a bed loops with
crossfades from t to t1. Repeats want different files, levels and pans: three identical cannon shots sound like one
sample played three times. Every edge is faded and the stem is high-passed at 30 Hz; its peaks are held to -1 dBFS.
audio/sfx_stem.json records the level a cue marked 0 sits at in the stem, which mix.py moves onto the narrator.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from yhstyle import audio as A  # noqa: E402

SOUND_SPEED = 343.0
START_DB = dict(fire=0, blast=0, hit=-2, burst=-3, burn=-16, air=-22, engine=-10, splash=-6)   # ESTIMATE, against the narrator
WHAT = dict(fire="{cal} mm gun fires", hit="round strikes armour", burst="burst of cannon fire", blast="explosion",
            burn="fire and smoke", splash="a shell falls in the sea: a column of water")


def jload(p, default=None):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return default


def draft(root, film):
    out = os.path.join(root, "audio", "sfx_cues.json")
    if os.path.exists(out):
        sys.exit(f"{out} is already there: edit it, or move it away to draft again")
    shots = jload(os.path.join(root, "plan", "shots.json"), [])
    events = jload(os.path.join(root, "plan", "events_built.json")) or jload(os.path.join(root, "plan", "events.json"), [])
    end = float(film.get("length") or (shots[-1]["t1"] if shots else 0.0))

    def shot_at(t):
        return next((s["name"] for s in shots if s["t0"] - 1e-6 <= t < s["t1"]), "")
    cues = [dict(t=0.0, t1=round(end, 2), bed=True, what="the place: its air, wind, distant battle (one bed a place)",
                 shot="", file="TODO", source="TODO", licence="TODO", db=START_DB["air"], pan=0.0)]
    for e in events:
        kind = e.get("kind")
        if kind not in WHAT:
            continue
        what = WHAT[kind].format(cal=int(float(e.get("calibre", 88))))
        if e.get("held"):
            what += f" (heard, not seen: {e['held']} is on its slow-motion close-up)"
        c = dict(t=round(float(e["t"]), 3), what=what, shot=shot_at(e["t"]), event=e.get("id", ""), file="TODO",
                 source="TODO", licence="TODO", db=START_DB[kind], pan=0.0)
        if kind == "burn":
            c.update(bed=True, t1=round(min(end, float(e["t"]) + float(e.get("dur", 1e9))), 2))
        cues.append(c)
        if kind == "fire" and e.get("miss") and e.get("arrives") is not None and float(e["arrives"]) < end:
            wet = film.get("theatre") == "sea"                   # a round that falls short: water, or earth
            cues.append(dict(t=round(float(e["arrives"]), 3), shot=shot_at(float(e["arrives"])), event=e.get("id", ""),
                             what=WHAT["splash"] if wet else "the round falls short: earth thrown up", file="TODO",
                             source="TODO", licence="TODO", db=START_DB["splash"], pan=0.0))
    moving = [s for s in shots if s.get("type") in ("hero", "track", "pass") and s.get("move") in ("track", "ride", "pan")]
    for s in moving:
        cues.append(dict(t=round(s["t0"], 3), t1=round(s["t1"], 3), bed=True, what=f"{s['subject']}: engine and tracks",
                         shot=s["name"], file="TODO", source="TODO", licence="TODO", db=START_DB["engine"], pan=0.0))
    cues.sort(key=lambda c: c["t"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(cues, open(out, "w"), indent=1)
    print(f"drafted {os.path.relpath(out, root)}: {len(cues)} cue(s), every file still TODO. An effect earns its place "
          "with a story beat or something on screen: delete the rest, add what the pictures need (a hatch, a shell "
          "casing, a turret motor), then give each cue its file, source and licence.")


def build(root, film, a):
    path = os.path.join(root, a.cues)
    cues = jload(path)
    if cues is None:
        sys.exit(f"no {a.cues}: draft it with --draft, or write it (the format is in this script's header)")
    n = int(round(float(film["length"]) * A.SR))
    problems, rows = [], []
    stem = np.zeros((n, 2), np.float32)
    cache = {}
    for k, c in enumerate(cues):
        tag = f"cue {k} at {float(c.get('t', 0)):.2f} s ({c.get('what', '?')})"
        missing = [key for key in ("file", "source", "licence") if not c.get(key) or "TODO" in str(c.get(key))]
        if missing:
            problems.append(f"{tag}: no {', '.join(missing)}")
            continue
        f = c["file"] if os.path.isabs(c["file"]) else os.path.join(root, c["file"])
        if not os.path.exists(f):
            problems.append(f"{tag}: no file {c['file']}")
            continue
        if f not in cache:
            cache[f] = A.load(f)
        x = cache[f]
        i0, i1 = int(float(c.get("from", 0.0)) * A.SR), int(float(c["to"]) * A.SR) if "to" in c else len(x)
        x = x[max(0, i0):max(i0 + 1, min(len(x), i1))]
        if not len(x) or float(np.abs(x).max()) < 1e-5:
            problems.append(f"{tag}: {c['file']} is silent over that stretch")
            continue
        lv = A.levels(x)                              # its own loudness: steady level for a bed, loudest 0.4 s else
        g = A.lin(A.NOMINAL + float(c.get("db", 0.0)) - (lv["median"] if c.get("bed") else lv["max"]))
        t = float(c["t"])
        far = float(c.get("far", 0.0))
        if far > 0:                                   # distance: later, quieter, duller
            t += far / SOUND_SPEED
            g *= min(1.0, 8.0 / max(far, 8.0)) ** 0.7
            lp = A.band(x, None, max(1200.0, 16000.0 * (30.0 / max(far, 30.0)) ** 0.6))
            x = lp if lp is not None else x
        x = A.pan(x, float(c.get("pan", 0.0)))
        if c.get("bed"):
            t1 = float(c.get("t1", film["length"]))
            need = int(max(0.0, t1 - t) * A.SR)
            xf = min(len(x) // 4, int(1.0 * A.SR))
            if len(x) < need and xf > 16:              # loop it, each join crossfaded
                out = x.copy()
                while len(out) < need:
                    head = x.copy()
                    out[-xf:] = out[-xf:] * A.ramp(xf, 1.0, 0.0)[:, None] + head[:xf] * A.ramp(xf, 0.0, 1.0)[:, None]
                    out = np.concatenate([out, head[xf:]])
                x = out
            x = A.fade(x[:need], float(c.get("fade_in", 0.6)), float(c.get("fade_out", 1.2)))
            start = int(t * A.SR)
        else:
            lead = A.attack_at(x) if c.get("align", "attack") == "attack" else 0
            x = A.fade(x, 0.004, float(c.get("fade_out", 0.03)))
            start = int(t * A.SR) - lead
        if start < 0:
            x, start = x[-start:], 0
        end = min(n, start + len(x))
        if end > start:
            stem[start:end] += x[:end - start] * g
        rows.append((float(c["t"]), c.get("shot", ""), c.get("what", ""), os.path.basename(c["file"]),
                     c["source"], c["licence"], float(c.get("db", 0.0)), float(c.get("pan", 0.0)),
                     "bed" if c.get("bed") else ""))
    if problems:
        for p in problems:
            print("FIX: " + p)
        sys.exit(f"sfx_stem.py: {len(problems)} cue(s) not ready: nothing written. Every effect is a recording with "
                 "its source and licence.")
    hp = A.band(stem, 30.0, None)
    stem = hp if hp is not None else stem
    pk = float(np.abs(stem).max())
    trim = 0.0
    if pk > A.lin(-1.0):
        trim = -1.0 - float(A.db(pk))
        stem *= A.lin(trim)
    out = os.path.join(root, a.out)
    A.save(out, stem)
    json.dump(dict(nominal_lufs=round(A.NOMINAL + trim, 2), cues=len(rows), note="a cue marked 0 dB peaks at "
                   "nominal_lufs (momentary loudness) in this stem; mix.py moves that onto the narrator's level"),
              open(os.path.splitext(out)[0] + ".json", "w"), indent=1)
    md = os.path.join(root, "out", "sound_cues.md")
    os.makedirs(os.path.dirname(md), exist_ok=True)
    with open(md, "w") as fh:
        fh.write(f"# Sound cues: {film.get('title', film.get('name', 'film'))}\n\n"
                 "Every effect is a licensed recording. dB is the cue's loudness against the narrator (its loudest "
                 "0.4 s; a bed's steady level); under his words the mix takes a further 6 dB off.\n\n"
                 "| Time | Shot | Effect | File | Source | Licence | dB | Pan |\n|---|---|---|---|---|---|---|---|\n")
        for t, shot, what, f, src, lic, d, p, bed in sorted(rows):
            fh.write(f"| {int(t // 60)}:{t % 60:05.2f} | {shot} | {what}{' (bed)' if bed else ''} | {f} | {src} | {lic} | "
                     f"{d:+.0f} | {p:+.1f} |\n")
    same = {}
    for r in rows:
        if not r[8]:
            same.setdefault((r[3], r[6], r[7]), []).append(r[0])
    twins = [(k, v) for k, v in same.items() if len(v) > 1]
    print(f"wrote {a.out} ({len(rows)} cue(s), peak {A.db(np.abs(stem).max()):.1f} dBFS"
          + (f", trimmed {trim:.1f} dB" if trim else "") + ") and out/sound_cues.md")
    for (f, d, p), ts in twins:
        print(f"note: {f} plays {len(ts)} times at the same level and pan ({', '.join(f'{t:.1f}' for t in ts)} s): "
              "vary the file, the level or the pan, or it reads as one sample on repeat")
    print("next: mix.py, then the cinematic skill's sfx_check.py mix on the stems.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--cues", default="audio/sfx_cues.json")
    ap.add_argument("--out", default="audio/sfx_stem.wav")
    a = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(a.project))
    film = jload(os.path.join(root, "film.json")) or sys.exit("sfx_stem.py: no film.json in " + root)
    if a.draft:
        draft(root, film)
    else:
        build(root, film, a)


if __name__ == "__main__":
    main()
