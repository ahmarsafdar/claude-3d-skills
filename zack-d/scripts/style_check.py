#!/usr/bin/env python3
"""Measure a render or a finished Short with the same tools that measured the reference Shorts, and say where
it sits against them (zack-d skill).

    $ZPY -I $ZD/scripts/style_check.py VIDEO [--words PROJECT/plan/words.json] [--captions PROJECT/plan/captions.json]
                                              [--era 2026|all] [--keep DIR] [--json OUT.json]

Each metric is compared with the p10-p90 range of the same metric across the reference Shorts
(tests/data/style_bands.json: 20 Shorts from 2026, or all 42). Fixed specs are checked where the style is
exact (caption position, no static shots, no overs). IN means inside the reference range; OUT means outside it.
OUT is a question to look at, not automatically a fault: a deliberately long macro take reads OUT on pacing.

  pacing     shot median, transitions per 10 s, whip share, static-shot share, motion-blurred frame share
  look       mean L* and chroma
  captions   on-screen share, words and seconds per phrase, top of the glyphs (1470) and centre (540), the widest
             caption (at most 820 px; exact from --captions, else the detected white box, which reads ~6 px narrow)
  audio      integrated LUFS, true peak (any over -1 dBTP is flagged even though the channel ships overs),
             words per minute (with --words)
The raw measurements stay in --keep DIR (analysis .npz, shots, captions, audio JSON) for a closer look with
measure/strip.py and measure/curves.py.
"""
import argparse
import json
import re
import os
import statistics
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "measure"))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import shots as shotmod  # noqa: E402
from zdstyle import config as zconfig, timing as ztiming  # noqa: E402

BANDS = os.path.join(HERE, "tests", "data", "style_bands.json")


def run(args):
    r = subprocess.run([sys.executable, "-I"] + args, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"{args[0]} failed:\n{r.stderr[-1500:]}")
    return r.stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--words")
    ap.add_argument("--captions", help="PROJECT/plan/captions.json: exact caption coverage instead of detection")
    ap.add_argument("--era", choices=["2026", "all"], default="2026")
    ap.add_argument("--keep")
    ap.add_argument("--json")
    a = ap.parse_args()
    video = os.path.abspath(os.path.expanduser(a.video))
    work = os.path.abspath(os.path.expanduser(a.keep)) if a.keep else tempfile.mkdtemp(prefix="zd_style_")
    os.makedirs(work, exist_ok=True)
    base = os.path.splitext(os.path.basename(video))[0]
    npz = os.path.join(work, base + ".npz")
    if not os.path.exists(npz):
        run([os.path.join(HERE, "measure", "analyze_video.py"), video, npz])
    d = np.load(npz)
    fps = float(d["fps"])
    events, D, dup, linked, blurry = shotmod.detect(d)
    n = len(D)
    bounds = [0] + [e["f"] for e in events] + [n]
    shots = [shotmod.shot_motion(d, bounds[i], bounds[i + 1], dup, linked, blurry) for i in range(len(bounds) - 1)]
    json.dump(dict(events=events, shots=shots), open(os.path.join(work, base + "_shots.json"), "w"), indent=1)
    dur = n / fps
    durs = [s["dur"] for s in shots]
    ev = [e["type"] for e in events]
    tracked = [s for s in shots if s.get("move") not in (None, "untracked")]
    m = {
        "duration_s": dur,
        "shot_median_s": statistics.median(durs),
        "transitions_per_10s": len(ev) / dur * 10,
        "whip_share": (ev.count("whip") / len(ev)) if ev else 0.0,
        "static_share": (sum(1 for s in tracked if s["move"] == "static") / len(tracked)) if tracked else 0.0,
        "blur_frac": float(np.mean([s["blur_frac"] for s in shots])),
        "L_mean": float(d["cstats"][:, 0].mean()),
        "chroma_mean": float(d["cstats"][:, 11].mean()),
    }
    cap_json = os.path.join(work, base + "_captions.json")
    if not os.path.exists(cap_json):
        run([os.path.join(HERE, "measure", "captions.py"), video, cap_json])
    cj = json.load(open(cap_json))
    # a phrase counts only if OCR reads words in it: white stitches on a dark wound or bright scenery in the band
    # also pass the white-with-dark-edge mask (How Stitches Work has no captions but read 77 % "covered")
    texty = [s for s in cj["segments"] if re.search(r"[A-Za-z]{2,}", s["text"])]
    segs = [s for s in texty if s["box"][2] >= 1440]        # scenery merged into the mask raises the box top
    if a.captions:                                           # exact: the phrases finish.py burned in
        caps = json.load(open(os.path.expanduser(a.captions)))
        m["caption_cover"] = min(1.0, sum(max(0.0, min(c[1], dur) - c[0]) for c in caps) / dur)
        cover_mode = "plan"
    else:                                                    # detector: a lower bound in busy white scenes
        m["caption_cover"] = min(1.0, sum(s["dur"] for s in texty) / dur)
        cover_mode = "detected"
    if segs:
        m["caption_words_median"] = float(statistics.median([s["words"] for s in segs]))
        m["caption_dur_median_s"] = float(statistics.median([s["dur"] for s in segs]))
        m["caption_top_y"] = float(statistics.median([s["box"][2] for s in segs]))
        m["caption_cx"] = float(statistics.median([s["cx"] for s in segs]))
    widest = ""
    if a.captions and caps:                                  # exact: the ink width finish.py draws
        widest = max((c[2] for c in caps), key=ztiming.caption_width_px)
        m["caption_w_max"] = float(ztiming.caption_width_px(widest))
    elif segs:                                               # detected white box (~6 px under the ink width)
        s_w = max(segs, key=lambda s: s["box"][1] - s["box"][0])
        widest = s_w["text"]
        m["caption_w_max"] = float(s_w["box"][1] - s_w["box"][0])
    has_audio = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip()
    if has_audio:
        aud_json = os.path.join(work, base + "_audio.json")
        if not os.path.exists(aud_json):
            run([os.path.join(HERE, "measure", "audio.py"), video, "-", aud_json])
        aj = json.load(open(aud_json))
        m["lufs"], m["true_peak"] = aj["lufs"], aj["true_peak"]
    if a.words:
        ws = json.load(open(os.path.expanduser(a.words)))
        ws = [(float(w["t0"]), w["w"]) if isinstance(w, dict) else (float(w[0]), str(w[1])) for w in ws]
        t = [x for x, w in ws if not re.fullmatch(r"\s*[\[(].*[\])]\s*[.,!?]?", w)]   # no [music] tokens
        if len(t) > 3:
            m["wpm"] = len(t) / (t[-1] - t[0] + 0.35) * 60

    bands = json.load(open(BANDS))["y2026" if a.era == "2026" else "all"]
    fixed = {
        "static_share": (None, 0.05, "the camera never stops (1 static shot in 388)"),
        "caption_top_y": (1464, 1476, "glyph tops at y 1470 on 1080x1920"),
        "caption_cx": (534, 546, "centred on x 540"),
        "caption_w_max": (None, zconfig.CAPTIONS["max_width_px"],
                          f"widest {widest!r}; the reference's widest is 813 px, and the Shorts like/comment column "
                          "starts near x 960"),
        "caption_cover": (0.95 if cover_mode == "plan" else 0.70, None,
                          "a caption on screen almost all the time" + ("" if cover_mode == "plan" else
                          "; detected coverage reads low in busy white scenes, pass --captions for the exact figure")),
        "true_peak": (None, -1.0, "no overs in delivery (the channel ships +0.8 dBTP; YouTube's AAC clips them)"),
    }
    rows = []
    for k, v in m.items():
        if k in fixed:
            lo, hi, why = fixed[k]
            ok = (lo is None or v >= lo) and (hi is None or v <= hi)
            ref = f"{'' if lo is None else lo}..{'' if hi is None else hi}  ({why})"
        elif k in bands:
            b = bands[k]
            ok = b["p10"] <= v <= b["p90"]
            ref = f"{b['p10']:g}..{b['p90']:g}  (median {b['p50']:g}, {b['n']} Shorts)"
        else:
            continue
        rows.append(dict(metric=k, value=round(v, 3), reference=ref, status="IN" if ok else "OUT"))
    print(f"{os.path.basename(video)}: {dur:.1f} s, {len(shots)} shots, transitions "
          + ", ".join(f"{t} {ev.count(t)}" for t in sorted(set(ev))))
    w = max(len(r["metric"]) for r in rows)
    for r in rows:
        print(f"  {r['status']:3s}  {r['metric']:{w}s}  {r['value']:>9}   reference {r['reference']}")
    outs = [r["metric"] for r in rows if r["status"] == "OUT"]
    print(("OUT: " + ", ".join(outs)) if outs else "all inside the reference ranges")
    print("(each range leaves out the 20 % most extreme reference Shorts, so a lone OUT is common; several OUTs on one "
          "theme, e.g. pacing, are worth a look)")
    print(f"raw measurements in {work}")
    if a.json:
        json.dump(dict(video=video, era=a.era, rows=rows, measured=m), open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
