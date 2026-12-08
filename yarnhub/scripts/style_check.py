#!/usr/bin/env python3
"""Measure a finished film (or a render) with the tools that measured the reference films, and say where it sits
against them (yarnhub skill; plain python3 and ffmpeg).

    python3 -I $YH/scripts/style_check.py VIDEO [--project PROJECT] [--kind sequence|film|trailer|short]
                                          [--pace land|jets|ships|trailer|short|pooled] [--keep DIR] [--json OUT.json]
                                          [--no-motion]

--project   reads film.json (kind, theatre, pace, loudness target), plan/words.json (the narration measures) and
            plan/shots.json (the planned cuts, against the cuts found in the picture)
--keep      keeps the raw measurements (measured.json, the motion log) for a closer look

IN is inside the reference films' range, OUT outside it, -- is information. OUT is a question to look at, not
automatically a fault: one engagement is not a whole film, and a deliberately long take reads OUT on pacing.

  format   16:9 (9:16 for a Short), 25 frames a second, the length for its kind
  pace     average and median shot, the mix of shot lengths, takes over 8 s, cuts in each minute. The cut detector
           is good to about +-10 % (hand-checked: 13 of 14 real cuts, one false cut on a muzzle flash).
  look     brightness (darkest 5 %, median, brightest 5 %), saturation, how much of the colour sits in one hue
           family, the tint of the shadows (neutral blacks)
  camera   the share of locked shots and the speed of the slow drifts, from whole-picture motion. It cannot see a
           push-in and reads a moving subject as a moving camera: a guide.
  sound    loudness against the film's own target (the reference films are louder, with peaks at full scale), true
           peak, loudness range, silences (the reference films have none), the side signal against the centre
  voice    with --project: the first word inside the first second, the narrator's pace, the share of the runtime
           he speaks over
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from yhstyle import config, timing  # noqa: E402
from measure import video_stats as vs  # noqa: E402


def jload(p, default=None):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return default


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--project")
    ap.add_argument("--kind", choices=tuple(config.FORMATS))
    ap.add_argument("--pace", choices=tuple(config.PACE))
    ap.add_argument("--keep")
    ap.add_argument("--json")
    ap.add_argument("--no-motion", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(a.video):
        sys.exit("style_check.py: no file " + a.video)
    root = os.path.abspath(os.path.expanduser(a.project)) if a.project else None
    film = (jload(os.path.join(root, "film.json")) if root else None) or {}
    kind = a.kind or film.get("kind") or "film"
    pace = config.pace_for(kind, film.get("theatre"), a.pace or film.get("pace"))
    words = jload(os.path.join(root, "plan", "words.json")) if root else None
    planned = jload(os.path.join(root, "plan", "shots.json")) if root else None
    B, AU = dict(config.BANDS), config.AUDIO
    if kind == "trailer":                   # the trailers' own pictures run a little darker and greyer than the films
        for key in ("luma_p05", "luma_p50", "luma_p95", "sat_mean", "top_family_share"):
            t = B.get("trailer_" + key)
            if t:
                B[key] = [min(B[key][0], t[0]), max(B[key][1], t[1])]
    lufs = float(film.get("lufs", AU["target_lufs"]))
    tp = float(film.get("true_peak", AU["target_true_peak"]))

    m = vs.measure(a.video, keep=a.keep, with_motion=not a.no_motion)
    fps, dur = m["fps"], m["frames"] / m["fps"]
    rows = []

    def row(ok, what, got, ref):
        rows.append(("--" if ok is None else "IN" if ok else "OUT", what, got, ref))

    def band(what, v, lo, hi, fmt="{:.1f}", unit="", note=""):
        # the edges are the reference films' own rounded lowest and highest: a value that rounds onto one is inside
        row(float(fmt.format(lo)) <= float(fmt.format(v)) <= float(fmt.format(hi)), what, fmt.format(v) + unit,
            f"{fmt.format(lo)}-{fmt.format(hi)}{unit}" + note)

    # ---- format
    w, h = m["width"], m["height"]
    tall = kind == "short"
    ar = (h / w) if tall else (w / h)
    row(abs(ar - 16 / 9) < 0.02, "frame", f"{w}x{h}", "9:16" if tall else "16:9, full frame, no bars")
    row(abs(fps - config.FPS) < 0.01 or (abs(fps - 24) < 0.05 and film.get("route") == "ai"), "frame rate", f"{fps:g} fps",
        f"{config.FPS} (the AI-video route stays at its clips' 24)")
    lo, hi = config.LENGTHS[kind]
    row(lo <= dur <= hi, "length", f"{dur:.1f} s", f"{lo}-{hi} s for a {kind}")

    # ---- pace: the planner's own rhythm table, on the cuts found in the picture
    shots = [dict(name=f"shot {i + 1} at {x / fps:.1f} s", t0=x / fps, t1=y / fps, dur=(y - x) / fps, move="TODO",
                  type="TODO") for i, (x, y) in enumerate(m["shots"])]
    met, prows, problems = timing.rhythm(shots, pace, None, kind)
    rows += prows
    if planned:
        n0 = len(planned)
        row(abs(len(shots) - n0) <= max(1, round(0.1 * n0)), "cuts found against the plan", f"{len(shots)} shots",
            f"{n0} planned (the detector is good to about 10 %; a muzzle flash can read as a cut)")

    # ---- look
    P = m["palette"]
    L = P["luma_pct"]
    night = film.get("look") in ("night", "arctic_night", "dusk_fires") or film.get("theatre") in ("night", "sea-night", "air-night")
    band("darkest 5 % of the picture", L["p05"], 0.0, B["luma_p05"][1] + 0.5, unit=" %",
         note=f" (reference {B['luma_p05'][0]}-{B['luma_p05'][1]}: real blacks, not lifted)")
    p50 = (10.0, B["luma_p50"][1]) if night else tuple(B["luma_p50"])
    band("median brightness", L["p50"], p50[0], p50[1], unit=" %",
         note=" (night films sit at the low end)" if night else " (low-key: the films are darker than they feel)")
    band("brightest 5 % starts at", L["p95"], B["luma_p95"][0] - (12 if night else 0), B["luma_p95"][1], unit=" %")
    band("saturation", P["sat_mean"], B["sat_mean"][0], B["sat_mean"][1], fmt="{:.2f}",
         note=" (one family, fairly saturated; stand-in materials read low)")
    fam = vs.hue_families(P.get("hue_share", {}))
    if fam:
        band(f"colour in one hue family ({fam[0][0].split(' (')[0]})", fam[0][1], B["top_family_share"][0], 1.0, fmt="{:.2f}",
             note=" (one family a film; the complement only as an accent)")
    sa, sb = P["tint_shadows_Lab"][1], P["tint_shadows_Lab"][2]
    row(abs(sa) <= 4 and abs(sb) <= 6, "shadow tint (Lab a, b)", f"{sa:+.1f}, {sb:+.1f}",
        f"near neutral (reference a {B['shadow_a'][0]:+.1f} to {B['shadow_a'][1]:+.1f}, b {B['shadow_b'][0]:+.1f} to "
        f"{B['shadow_b'][1]:+.1f})")

    # ---- camera
    if "motion" in m:
        mo = m["motion"]
        n = max(1, len(shots))
        p = sum(B["still_share"]) / 2
        tol = max(B["still_share"][1] - p, 1.5 * math.sqrt(p * (1 - p) / n))
        cam = kind in ("film", "sequence")      # the trailers and Shorts were not measured for motion: information there

        def crow(ok, *rest):
            row(ok if cam else None, *rest)
        crow(abs(mo["still"] - p) <= tol + 0.005, "locked shots (whole-picture motion)", f"{100 * mo['still']:.0f} %",
            f"{100 * max(0, p - tol):.0f}-{100 * min(1, p + tol):.0f} % (reference {100 * B['still_share'][0]:.0f}-"
            f"{100 * B['still_share'][1]:.0f} %; a guide: it cannot see a push-in)")
        if mo.get("slow_drift_median") is not None and cam:
            band("slow drifts move at", mo["slow_drift_median"], config.DRIFT["lo"], config.DRIFT["hi"],
                 unit=" % of the width a second", note=" (heavy and slow, never a whip)")
        elif mo.get("slow_drift_median") is not None:
            row(None, "slow drifts move at", f"{mo['slow_drift_median']:.1f} % of the width a second",
                f"{config.DRIFT['lo']:.1f}-{config.DRIFT['hi']:.1f} in the films")
        fast = mo["share"].get("fast move", 0.0) + mo["share"].get("erratic/shake", 0.0)
        hi = B["fast_share"][1] + max(0.03, 1.5 * math.sqrt(0.16 / n))
        crow(fast <= hi + 0.005, "fast or shaking shots", f"{100 * fast:.0f} %",
            f"up to {100 * hi:.0f} % (reference {100 * B['fast_share'][0]:.0f}-{100 * B['fast_share'][1]:.0f} %: shots "
            "fired, hits, blasts and fast passes; the measure reads a fast subject as a fast camera)")

    # ---- sound
    if "sound" in m:
        s = m["sound"]
        if root:
            row(abs(s["lufs"] - lufs) <= 0.6, "loudness", f"{s['lufs']:.1f} LUFS",
                f"{lufs:g} (this film's target; the reference films run {B['lufs'][0]} to {B['lufs'][1]})")
            row(s["true_peak"] <= tp + 0.2, "true peak", f"{s['true_peak']:.1f} dBTP",
                f"{tp:g} or under (the reference films peak at full scale and over; YouTube's encode clips overs)")
        else:
            row(-14.6 <= s["lufs"] <= B["lufs"][1] + 0.3, "loudness", f"{s['lufs']:.1f} LUFS",
                f"-14 (what YouTube plays at) up to the reference films' {B['lufs'][0]} to {B['lufs'][1]}; this skill "
                f"masters at {AU['target_lufs']:g}")
            row(None, "true peak", f"{s['true_peak']:.1f} dBTP",
                f"this skill holds {AU['target_true_peak']:g}; the reference films peak at {B['true_peak'][0]:+.1f} to "
                f"{B['true_peak'][1]:+.1f}, which an AAC encode clips")
        if dur >= 180:
            band("loudness range", s["lra"], B["lra"][0], B["lra"][1], unit=" LU")
        else:
            row(None, "loudness range", f"{s['lra']:.1f} LU", f"whole films {B['lra'][0]}-{B['lra'][1]}; a short piece reads narrower")
        row(not s["silences"], "stretches of 0.5 s under -40 dB", str(len(s["silences"])),
            "none: music or the air of the place runs under everything")
        if s.get("side_vs_mid_db") is not None:
            row(None, "side signal against the centre", f"{s['side_vs_mid_db']:+.1f} dB",
                f"about {config.SOUND_REF['side_vs_mid_db']} dB: nearly mono")
    else:
        row(False, "sound", "none", "a mixed track")

    # ---- voice
    if words:
        nar = timing.narration(words, dur)
        N = config.NARRATION
        row(nar["first_word"] <= 1.0, "first word of narration", f"{nar['first_word']:.2f} s",
            "inside the first second: no intro, no logo")
        row(None, "narrator's pace while speaking", f"{nar['wpm_speaking']:.0f} wpm",
            f"{N['wpm_speaking'][0]}-{N['wpm_speaking'][1]} in the reference; the narrator's own pace is kept")
        row(None, "runtime under narration", f"{100 * nar['runtime_share']:.0f} %",
            f"{100 * N['runtime_share'][0]:.0f}-{100 * N['runtime_share'][1]:.0f} %")

    wide = max(len(r[1]) for r in rows)
    wv = max(len(str(r[2])) for r in rows)
    print(f"{os.path.basename(a.video)}: {kind}, pace '{pace['name']}' ({pace['note']})")
    for st, what, got, ref in rows:
        print(f"  {st:3s} {what:{wide}s}  {str(got):{wv}s}  {ref}")
    short = [x for x in shots if x["dur"] < 0.6]
    notes = [pr for pr in problems if "too short to read" not in pr]
    if short:
        notes.append(f"{len(short)} shot(s) under 0.6 s found (at " + ", ".join(f"{x['t0']:.1f}" for x in short[:8])
                     + (" ..." if len(short) > 8 else "") + " s): a muzzle flash can read as a cut; a real shot that "
                     "short cannot be read")
    problems = notes
    for pr in problems:
        print("  note: " + pr)
    out_n = sum(1 for r in rows if r[0] == "OUT")
    print(f"{sum(1 for r in rows if r[0] == 'IN')} IN, {out_n} OUT, {sum(1 for r in rows if r[0] == '--')} for information. "
          + ("Each OUT is a question: look at it, fix it or name why it stands." if out_n else "Inside the reference on "
             "every measure. The measures cannot see taste: watch it against a reference film too."))
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        json.dump(dict(video=os.path.abspath(a.video), kind=kind, pace=pace["name"], rows=rows, notes=problems,
                       edit=m["edit"], by_minute=m["by_minute"], palette=P, motion=m.get("motion"), sound=m.get("sound")),
                  open(a.json, "w"), indent=1)
        print("wrote " + a.json)


if __name__ == "__main__":
    main()
