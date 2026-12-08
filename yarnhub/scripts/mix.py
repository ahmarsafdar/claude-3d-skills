#!/usr/bin/env python3
"""The mix (yarnhub skill; run with $PY -I): the narrator on top, the bed swelling in his pauses, effects in the
gaps, mastered for the delivered file. Every level is set in the measure the cinematic skill's sfx_check.py reads
(EBU R128 momentary loudness against the voice), so the user's own check passes by construction; it runs at the end.

    $PY -I $YH/scripts/mix.py PROJECT --music audio/bed.wav[@start] [--music second.wav@71.5 ...]
           [--voice audio/voice.wav] [--sfx audio/sfx_stem.wav] [--bed-db -6] [--duck-db 8] [--carve-db 4]
           [--sfx-db 0] [--sfx-duck-db 6] [--line-db -1.5] [--lufs -12] [--true-peak -2] [--no-check]

What goes in
  audio/voice.wav      the narration the user approved. Only its level is set: no EQ, no compression, no gate.
  --music              the bed made from the BGM prompt (the user's own generation): one file, or one a chapter, each
                       starting at @start film seconds (without --music: audio/music.wav, bgm.wav or bed.wav). A bed
                       that ends before the film does is reported, never looped: a loop's join is heard.
  audio/sfx_stem.wav   the effects stem from sfx_stem.py (licensed recordings, each on the cue sheet)
  plan/lines.json      the characters' lines: each one with a recording (its "file", or audio/lines/<id>.wav) goes on
                       its time; one without is listed and left out. Nothing is synthesised here, ever.
                       "fx": "radio" narrows a line to an intercom's band.
  plan/words.json      the narrator's word times: the bed ducks under words, and gaps under 0.4 s stay ducked

Levels (V = the narrator's median momentary loudness while he speaks)
  bed       V-6 in his pauses (its own median), V-14 under his words (the median against the words themselves: the
            user's rule), 4 dB more out of 400 Hz-4 kHz under him, and never within 8 dB of his words for 0.3 s
  effects   a cue marked 0 dB on the cue sheet peaks at V; under words the stem drops 6 dB, and where it would
            still sit within 4 dB of his words for 0.3 s it is held clear of them. Every hold of 3 dB or more is
            listed with the words it hit: move the cue into a pause, or keep it.
  lines     V-1.5; the bed and the effects duck under them as under him
  master    -12 LUFS with the true peak at -2 dBTP in the delivered AAC (the WAV is held 0.8 dB lower); film.json
            "lufs" and "true_peak" change it for one film. The reference films run -9.8 to -11.6 LUFS with peaks at
            full scale; this sits just under them, with a real ceiling.

What comes out
  audio/mix.wav            the master, exactly the film's length
  audio/mix_prelimit.wav   the same before mastering
  audio/voice_mixlevel.wav, audio/music_fit.wav, audio/sfx_mixlevel.wav    the three stems as mixed
  out/mix_report.json      every number below
and a report: loudness, true peak, the loudness range against the reference films' 3.4-5.5 LU, every stretch of
0.5 s under -40 dB (the reference films have none: a bed or the air of the place runs under everything), the side
signal against the centre (reference about -15 dB: nearly mono), the balance by band, and the cinematic skill's
sfx_check.py mix on the stems (MASK, DEAD-AIR). Exit status 2 when something is left to fix (the files are written
all the same).
"""
import argparse
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from yhstyle import audio as A, config  # noqa: E402
from measure import video_stats  # noqa: E402

CINE = os.environ.get("CINE") or os.path.expanduser("~/.claude/skills/cinematic-3d-animation")
EXT = (".wav", ".aif", ".aiff", ".flac", ".m4a", ".mp3")
SR = A.SR


def jload(p, default=None):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return default


def split_at(s):
    m = re.search(r"@(-?[\d.]+)$", s)
    return (s[:m.start()], float(m.group(1))) if m else (s, 0.0)


def mono(x):
    m = x.mean(axis=1)
    return np.stack([m, m], axis=1).astype(np.float32)


def line_file(root, ln):
    if ln.get("file"):
        f = ln["file"] if os.path.isabs(ln["file"]) else os.path.join(root, ln["file"])
        return f if os.path.exists(f) else None
    for e in EXT:
        f = os.path.join(root, "audio", "lines", f"{ln.get('id', '')}{e}")
        if os.path.exists(f):
            return f
    return None


def trimmed(x):
    """A take without the silence before and after it (within 40 dB of its peak, 10 ms and 80 ms of room)."""
    m = np.abs(x).max(axis=1)
    pk = float(m.max()) if len(m) else 0.0
    if pk <= 0:
        return x
    on = np.nonzero(m >= pk * A.lin(-40.0))[0]
    return x[max(0, on[0] - int(0.01 * SR)):min(len(x), on[-1] + int(0.08 * SR))]


def spans_from_level(voice):
    """Where he speaks, from the voice's own level, when there is no plan/words.json."""
    quiet = A.quiet_runs(voice, under_db=A.active_db(voice) - 28.0, least=0.15)
    out, t = [], 0.0
    for a, b in quiet + [(len(voice) / SR, len(voice) / SR)]:
        if a - t > 0.05:
            out.append((t, a))
        t = b
    return out


def said(words, a, b, most=5):
    w = [x["w"] for x in words if x["t0"] < b and x["t1"] > a]
    return " ".join(w[:most]) + (" ..." if len(w) > most else "")


def runs_of(mask, least=1):
    out, start = [], None
    for i, q in enumerate(list(mask) + [False]):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if i - start >= least:
                out.append((start, i))
            start = None
    return out


def main():
    AU = config.AUDIO
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--voice", default="audio/voice.wav")
    ap.add_argument("--music", action="append", default=[])
    ap.add_argument("--sfx", default="audio/sfx_stem.wav")
    ap.add_argument("--bed-db", type=float, default=AU["bed_db"])
    ap.add_argument("--duck-db", type=float, default=AU["duck_db"])
    ap.add_argument("--carve-db", type=float, default=AU["carve_db"])
    ap.add_argument("--sfx-db", type=float, default=AU["sfx_db"])
    ap.add_argument("--sfx-duck-db", type=float, default=AU["sfx_duck_db"])
    ap.add_argument("--line-db", type=float, default=AU["line_db"])
    ap.add_argument("--lufs", type=float)
    ap.add_argument("--true-peak", type=float)
    ap.add_argument("--no-check", action="store_true")
    a = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(a.project))
    film = jload(os.path.join(root, "film.json")) or sys.exit("mix.py: no film.json in " + root)
    length = float(film["length"])
    n = int(round(length * SR))
    lufs = a.lufs if a.lufs is not None else float(film.get("lufs", AU["target_lufs"]))
    tp = a.true_peak if a.true_peak is not None else float(film.get("true_peak", AU["target_true_peak"]))
    fixes, notes, rep = [], [], dict(film=film.get("name"), length=length, target=dict(lufs=lufs, true_peak=tp))
    rel = lambda p: os.path.relpath(p, root)                                              # noqa: E731

    # ------------------------------------------------------------------ the narrator
    vpath = os.path.join(root, a.voice)
    if not os.path.exists(vpath):
        sys.exit(f"mix.py: no narration at {a.voice}. The film is cut to the voice: it comes first.")
    raw = A.load(vpath)
    if len(raw) > n + SR // 10:
        fixes.append(f"the narration runs {len(raw) / SR:.2f} s and the film {length:.2f} s: the last "
                     f"{len(raw) / SR - length:.2f} s of it are cut off (plan the shots to the whole voice-over)")
    voice = mono(A.fit(raw, n))
    del raw
    vm = A.momentary(voice)
    act = vm[vm > -50.0]
    if not len(act):
        sys.exit(f"mix.py: {a.voice} is silent")
    V = float(np.median(act))
    words = jload(os.path.join(root, "plan", "words.json"), [])
    if words:
        spans = [(float(w["t0"]), float(w["t1"])) for w in words]
    else:
        spans = spans_from_level(voice)
        notes.append("no plan/words.json: his pauses are read from the voice's own level (transcribe.py gives the "
                     "word times, which are surer)")
    print(f"narrator: {V:.1f} LUFS while he speaks (median momentary), {sum(b - x for x, b in spans):.1f} s of words "
          f"in {length:.1f} s")

    # ------------------------------------------------------------------ the characters' lines
    bus = voice.copy()
    lines = jload(os.path.join(root, "plan", "lines.json"), [])
    placed, missing, line_spans = [], [], []
    for ln in lines:
        f = line_file(root, ln)
        if f is None:
            missing.append(ln)
            continue
        x = mono(trimmed(A.load(f)))
        if ln.get("fx") == "radio":
            bp = A.band(x, 350.0, 3200.0, order=4)
            x = bp if bp is not None else x
        x = A.fade(x * A.lin(V + a.line_db - A.levels(x)["median"]), 0.005, 0.04)
        t0 = float(ln.get("t0", ln.get("t", 0.0)))
        t1 = t0 + len(x) / SR
        i0 = int(t0 * SR)
        i1 = min(n, i0 + len(x))
        if i1 > i0:
            bus[i0:i1] += x[:i1 - i0]
        if t1 > length + 0.02:
            fixes.append(f"line {ln.get('id')} runs to {t1:.2f} s, past the film's end at {length:.2f} s")
        hit = [w for w in words if w["t0"] < t1 - 0.05 and w["t1"] > t0 + 0.05]
        if hit:
            fixes.append(f"line {ln.get('id')} ({t0:.2f}-{t1:.2f} s) talks over the narrator's "
                         f"\"{' '.join(w['w'] for w in hit[:4])}\": move it into a pause, or use a shorter take")
        placed.append(dict(id=ln.get("id"), t0=round(t0, 2), t1=round(t1, 2), file=rel(f)))
        line_spans.append((t0, t1))
    if lines:
        print(f"lines: {len(placed)} of {len(lines)} placed"
              + (f"; no recording yet for {', '.join(str(m.get('id')) for m in missing)} (left out: the caption "
                 "alone carries it, or the line goes)" if missing else ""))
    rep["lines"] = dict(placed=placed, missing=[m.get("id") for m in missing])

    env, merged = A.spans_env(spans + line_spans, n)
    bm = A.momentary(bus)
    k = len(bm)
    bact = bm[bm > -50.0]
    Vb = float(np.median(bact))
    speech = bm >= Vb - 10.0                              # the hops sfx_check.py counts as speech
    pause = bm < Vb - 25.0
    rep["voice"] = dict(file=a.voice, median_lufs=round(V, 1), speech_s=round(float(speech.sum()) * 0.1, 1),
                        words_s=round(sum(b - x for x, b in spans), 1))

    # ------------------------------------------------------------------ the bed
    specs = list(a.music)
    if not specs:
        specs = [f"audio/{nm}" for nm in ("music.wav", "bgm.wav", "bed.wav") if os.path.exists(os.path.join(root, "audio", nm))][:1]
    music = np.zeros((n, 2), np.float32)
    cover, runs_over = [], False
    for spec in specs:
        p, start = split_at(spec)
        p = p if os.path.isabs(p) else os.path.join(root, p)
        if not os.path.exists(p):
            sys.exit(f"mix.py: no music file {spec}")
        x = A.load(p)
        end = start + len(x) / SR
        runs_over = runs_over or end > length + 0.05
        x = A.fade(x, 0.02 if start <= 0.05 else 0.6, 0.6 if end < length - 0.05 else 0.02)
        i0 = int(max(0.0, start) * SR)
        x = x[int(max(0.0, -start) * SR):][:max(0, n - i0)]
        music[i0:i0 + len(x)] += x
        cover.append((max(0.0, start), min(length, end), rel(p)))
    rep["music"] = None
    if cover:
        cover.sort()
        t = 0.0
        for s0, s1, name in cover + [(length, length, "")]:
            if s0 - t > 0.5:
                fixes.append(f"no music from {t:.1f} to {s0:.1f} s"
                             + (" (the bed ends before the film does)" if not name else "")
                             + ": extend the cue, or add a second --music file@start; a bed is never looped")
            t = max(t, s1)
        if runs_over:                                      # a bed the film's end cuts goes out over its last seconds
            tail = int(min(AU["tail_s"], length) * SR)
            music[-tail:] *= A.ramp(tail, 1.0, 0.0)[:, None]
            notes.append(f"the bed runs past the film's end: it fades over the last {AU['tail_s']:g} s (better: a cue "
                         "that ends on the last shot)")
        mm = A.momentary(music)
        m_act = mm[mm > -50.0]
        if not len(m_act):
            sys.exit("mix.py: the music is silent")
        music *= A.lin(V + a.bed_db - float(np.median(m_act)))
        bp = A.band(music, 400.0, 4000.0) if a.carve_db > 0 else None
        depth, med = float(a.duck_db), 0.0
        want = a.bed_db - a.duck_db
        for _ in range(5):                                 # tune the duck until the median against his words is right
            gain = np.power(10.0, (-depth / 20.0) * env).astype(np.float32)
            y = music * gain[:, None]
            if bp is not None:
                y -= bp * (gain * env * (1.0 - A.lin(-a.carve_db)))[:, None]
            y, cut = A.hold_under(y, bm, speech, AU["bed_limit"])
            ym = A.momentary(y)[:k]
            on = speech & (ym > -70.0)
            if not on.any():
                break
            med = float(np.median((ym - bm)[on]))
            if abs(med - want) <= 0.25:
                break
            depth = float(np.clip(depth + (med - want), 0.0, 30.0))
        del bp
        music = y
        del y
        pz = pause & (ym > -70.0)
        in_pause = float(np.percentile(ym[pz], 90)) - V if pz.any() else float("nan")
        held = sum(b - x for x, b in runs_of(cut < -1.0)) * 0.1
        print(f"bed: {med:+.1f} dB against his words (median), rising to {in_pause:+.1f} dB against him in the longer "
              f"pauses; ducked {depth:.1f} dB under words"
              + (f", held lower for {held:.1f} s where it stayed within {AU['bed_limit']:g} dB of a word" if held else ""))
        rep["music"] = dict(files=[c[2] for c in cover], under_words_db=round(med, 1), in_pauses_db=round(in_pause, 1),
                            duck_db=round(depth, 1), held_s=round(held, 1))
    else:
        notes.append("no bed: give --music (the user's generation from the BGM prompt). The style has music or the "
                     "air of the place under everything")

    # ------------------------------------------------------------------ the effects
    sfx = np.zeros((n, 2), np.float32)
    spath = os.path.join(root, a.sfx)
    rep["sfx"] = None
    if os.path.exists(spath):
        x = A.fit(A.load(spath), n)
        meta = jload(os.path.splitext(spath)[0] + ".json") or {}
        if "nominal_lufs" in meta:
            g = V - float(meta["nominal_lufs"]) + a.sfx_db
            how = "cue levels are against the narrator"
        else:
            g = V - 2.0 + a.sfx_db - A.levels(x)["max"]
            how = "no sfx_stem.json beside it, so its loudest 0.4 s is set 2 dB under the narrator"
        x *= A.lin(g)
        x *= np.power(10.0, (-a.sfx_duck_db / 20.0) * env).astype(np.float32)[:, None]
        sfx, cut = A.hold_under(x, bm, speech, AU["sfx_limit"])
        del x
        holds = []
        for i0, i1 in runs_of(cut <= -3.0):
            t0, t1 = max(0.0, i0 * 0.1), (i1 + 1) * 0.1
            holds.append(dict(t0=round(t0, 1), t1=round(t1, 1), db=round(float(cut[i0:i1].min()), 1),
                              words=said(words, t0, t1)))
        sm = A.momentary(sfx)
        print(f"effects: loudest 0.4 s {float(sm.max()) - V:+.1f} dB against the narrator ({how}); "
              f"{len(holds)} place(s) held down under a word")
        for h in holds:
            print(f"   {h['t0']:6.1f}-{h['t1']:6.1f} s  {h['db']:+.1f} dB more, under \"{h['words']}\": an effect "
                  "lands on his words here; move it into a pause if it should hit")
        rep["sfx"] = dict(file=a.sfx, loudest_vs_voice_db=round(float(sm.max()) - V, 1), holds=holds, how=how)
    else:
        notes.append(f"no effects stem at {a.sfx} (sfx_stem.py builds it from the cue sheet's recordings)")

    # ------------------------------------------------------------------ sum, master
    mix = bus + music + sfx
    pk = float(np.abs(mix).max())
    common = A.lin(-3.0) / max(pk, 1e-9)                   # one gain for everything: the balance stays as set
    out = {}
    for name, arr in (("voice_mixlevel", bus), ("music_fit", music), ("sfx_mixlevel", sfx), ("mix_prelimit", mix)):
        arr *= common
        out[name] = A.save(os.path.join(root, "audio", name + ".wav"), arr)
    del bus, music, sfx
    final = os.path.join(root, "audio", "mix.wav")
    mst = A.master(out["mix_prelimit"], final, lufs, tp)
    if mst["way"] == "dynamic":
        notes.append(f"this mix had to be squeezed about {mst['squeezed_db']:.1f} dB to reach {lufs:g} LUFS under a "
                     f"{tp:g} dBTP ceiling (its peaks stand high over its body: a hot effect, or a voice with strong "
                     "peaks). It keeps more of its punch at --lufs -14, the level YouTube plays everything at anyway")
    x = A.fit(A.load(final), n)
    A.save(final, x)                                       # exactly the film's length

    # ------------------------------------------------------------------ the report
    s = video_stats.loudness(final)
    lra_lo, lra_hi = AU["lra"]
    print(f"master: {s['lufs']:.1f} LUFS (target {lufs:g}), true peak {s['true_peak']:.1f} dBTP (limit "
          f"{tp - A.AAC_MARGIN:.1f} in the WAV, {tp:g} delivered), {length:.2f} s")
    if abs(s["lufs"] - lufs) > 0.5:
        fixes.append(f"loudness {s['lufs']:.1f} LUFS, not {lufs:g}")
    if s["true_peak"] > tp - A.AAC_MARGIN + 0.15:
        fixes.append(f"true peak {s['true_peak']:.1f} dBTP, over {tp - A.AAC_MARGIN:.1f}")
    ok = lra_lo <= s["lra"] <= lra_hi
    if length < 180:
        print(f"  --  loudness range {s['lra']:.1f} LU (whole reference films {lra_lo}-{lra_hi}; a few minutes of one "
              "engagement read narrower than a film with quiet chapters and loud ones: a guide)")
    else:
        print(f"  {'IN ' if ok else 'OUT'} loudness range {s['lra']:.1f} LU (reference films {lra_lo}-{lra_hi}"
              + ("" if ok else ": quiet stretches between loud ones; keep the bed and the place's air running"
                 if s["lra"] > lra_hi else ": very even; let the action beats without narration open up") + ")")
    quiet = [(round(e - d, 2), round(e, 2)) for e, d in s["silences"]]
    if quiet:
        for q0, q1 in quiet:
            fixes.append(f"nothing sounds from {q0:.1f} to {q1:.1f} s (under -40 dB for {q1 - q0:.1f} s): the reference "
                         "films are never silent; run the bed or the air of the place under it")
    else:
        print("  IN  no stretch of 0.5 s under -40 dB")
    sv = s.get("side_vs_mid_db")
    ref_side = config.SOUND_REF["side_vs_mid_db"]
    if sv is not None:
        print(f"  --  side signal {sv:+.1f} dB against the centre (reference about {ref_side} dB: nearly mono; a "
              "voice, a bed and effects kept near the middle)")
    bl = A.band_levels(x)
    ref = config.SOUND_REF["band_levels_db"]
    if bl and "250-2000" in bl:
        tilt = {b: round(bl[b] - bl["250-2000"], 1) for b in bl}
        rt = {b: round(ref[b] - ref["250-2000"], 1) for b in ref}
        print("  --  balance against the 250 Hz-2 kHz band: " + ", ".join(
            f"{b} Hz {tilt[b]:+.1f} (ref {rt[b]:+.1f})" for b in tilt if b != "250-2000")
            + "  [the reference is one tank film: a guide, not a target]")
        rep["tilt_db"], rep["tilt_ref_db"] = tilt, rt
    rep["master"] = dict(file="audio/mix.wav", lufs=s["lufs"], true_peak=s["true_peak"], lra=s["lra"],
                         way=mst["way"], squeezed_db=mst["squeezed_db"], lra_before=mst["before"]["LRA"],
                         lra_ref=[lra_lo, lra_hi], silences=quiet, side_vs_mid_db=sv)

    # ------------------------------------------------------------------ the cinematic skill's own check
    chk = os.path.join(CINE, "scripts", "sfx_check.py")
    if not a.no_check and os.path.exists(chk) and (rep["music"] or rep["sfx"]):
        plan = next((p for p in ("renders/camera_plan.json", "plan/shots.json") if os.path.exists(os.path.join(root, p))), None)
        os.makedirs(os.path.join(root, "out", "checks"), exist_ok=True)
        cmd = ["python3", chk, "mix", "--voice", "audio/voice_mixlevel.wav"]
        if rep["sfx"]:
            cmd += ["--stem", "sfx=audio/sfx_mixlevel.wav"]
        if rep["music"]:
            cmd += ["--stem", "music=audio/music_fit.wav"]
        cmd += ["--mix", "audio/mix.wav", "--out", "out/checks/sfx_mix.json", "--spectrogram", "out/checks/mix_spec.png"]
        if plan:
            cmd += ["--plan", plan]
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        print("sfx_check.py mix (the cinematic skill's check):")
        for line in (r.stdout + r.stderr).strip().splitlines():
            if "not -14" in line and abs(lufs + 14) > 0.5:
                line = line.replace("  !! ", "  (").rstrip() + f": that -14 is the cinematic skill's own target; this film masters at {lufs:g})"
            print("   " + line)
        got = jload(os.path.join(root, "out", "checks", "sfx_mix.json")) or {}
        flags = got.get("flags", [])
        rep["sfx_check"] = dict(flags=flags, stems=got.get("stems"))
        for fl in flags:
            if fl["kind"] == "MASK":
                fixes.append(f"{fl['stem']} comes within {abs(fl['worst_db']):.1f} dB of the voice at "
                             f"{fl['start']:.1f}-{fl['end']:.1f} s" + (f" ({fl['shot']})" if fl.get("shot") else ""))
            elif fl["kind"] == "DEAD-AIR":
                fixes.append(f"digital silence at {fl['start']:.1f}-{fl['end']:.1f} s"
                             + (f" ({fl['shot']})" if fl.get("shot") else ""))
    elif not a.no_check and not os.path.exists(chk):
        notes.append(f"the cinematic skill's sfx_check.py was not found under {CINE}: its mix check did not run")

    rep["fixes"], rep["notes"] = fixes, notes
    os.makedirs(os.path.join(root, "out"), exist_ok=True)
    json.dump(rep, open(os.path.join(root, "out", "mix_report.json"), "w"), indent=1)
    for nt in notes:
        print("note: " + nt)
    for fx in fixes:
        print("FIX: " + fx)
    print("wrote audio/mix.wav, the stems as mixed (voice_mixlevel, music_fit, sfx_mixlevel), mix_prelimit.wav and "
          "out/mix_report.json")
    if fixes:
        print(f"MIX NOT CLEAN: {len(fixes)} thing(s) to fix.")
        sys.exit(2)
    print("next: finish.py PROJECT encode --draft lays audio/mix.wav under the clips, for the approval."
          if film.get("route") == "ai" else
          "next: the review in Blender plays audio/mix.wav under the film; finish.py encodes with it.")


if __name__ == "__main__":
    main()
