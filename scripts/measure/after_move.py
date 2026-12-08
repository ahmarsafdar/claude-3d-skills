#!/usr/bin/env python3
"""What the reference Shorts' camera does after a push-in or pull-out slows down (the filler drift's direction).

    $ZPY -I $ZD/scripts/measure/after_move.py [REF] [--json OUT]     (REF: ~/ZackDFilmsStyle/ref, with analysis/*.npz
                                                                     from analyze_video.py and shots/*.json from shots.py)

For every push_in / pull_out shot: the per-frame ln scale (the LK + RANSAC similarity, caption band masked) over the
shot's tracked frames (linked, not a duplicate frame), smoothed by a 3-step median. After the move's peak speed, the
TAIL is the tracked frames once the speed has fallen under 25 % of the peak and stays there, to the shot's end. A tail
of 4 or more frames is classed by its mean step, signed along the move: "keeps going" at 0.0005 ln a frame
(0.015 ln/s) or more, "turns round" at -0.0005 or less (slow under 0.005 ln a frame, about 0.15 ln/s; a fast one is a
whip or new move starting), "still" between. It also gives the zoom during pan and tilt shots.

On the 42 reference Shorts (2026-11-29): after a pull-out slows, 23 of 35 tails keep drifting back (median
0.094 ln/s), 1 is still, 2 creep back in (the 9/11 Short's jump-cut montage and 5 noisy frames) and 9 turn round fast
(8 into a whip, 1 into a cut); after a push-in, 26 of 52 keep going in (median 0.100 ln/s), 9 still, 9 creep back,
8 turn round fast. The zoom during the 208 pan and tilt shots goes either way (44 % in, 43 % out, median +0.004 ln/s).
"""
import argparse
import glob
import json
import os
import sys
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shots import detect  # noqa: E402

KEEP = 0.0005          # ln a frame: 0.015 ln/s, half the engine's filler drift
FAST = 0.005           # ln a frame: about 0.15 ln/s, a turn faster than this is a new move starting


def tails(ref):
    rows, pans = [], []
    for sj in sorted(glob.glob(os.path.join(ref, "shots", "*.json"))):
        vid = os.path.basename(sj)[:-5]
        shots = json.load(open(sj))["shots"]
        d = np.load(os.path.join(ref, "analysis", vid + ".npz"))
        _, _, dup, linked, _ = detect(d)
        sim = d["sim"]
        for k, sh in enumerate(shots):
            a, b, mv = sh["start"], sh["end"], sh["move"]
            idx = [i for i in range(a + 1, b) if linked[i] and not dup[i] and not np.isnan(sim[i, 0])]
            if len(idx) < 8:
                continue
            s = np.log(sim[idx, 0].astype(float))
            if mv in ("pan_left", "pan_right", "tilt_up", "tilt_down"):
                pans.append(dict(video=vid, shot=k, move=mv, zoom_mean=float(s.mean())))
                continue
            if mv not in ("push_in", "pull_out"):
                continue
            sign = 1 if mv == "push_in" else -1
            along = np.array([np.median(s[max(0, i - 1):i + 2]) for i in range(len(s))]) * sign
            peak_i = int(np.argmax(along))
            if along[peak_i] <= 0.002:
                continue
            t0 = [i for i in range(peak_i, len(along)) if along[i] >= 0.25 * along[peak_i]][-1] + 1
            tail = s[t0:] * sign
            if len(tail) < 4:
                continue
            m = float(tail.mean())
            kind = "keeps going" if m >= KEEP else "still" if m > -KEEP else \
                ("turns round slowly" if m > -FAST else "turns round fast")
            rows.append(dict(video=vid, shot=k, move=mv, tail_frames=len(tail), tail_mean_ln_s=m * 29.97, kind=kind,
                             next=shots[k + 1]["in"] if k + 1 < len(shots) else "end"))
    return rows, pans


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref", nargs="?", default=os.path.expanduser("~/ZackDFilmsStyle/ref"))
    ap.add_argument("--json")
    a = ap.parse_args()
    rows, pans = tails(a.ref)
    for mv in ("pull_out", "push_in"):
        r = [x for x in rows if x["move"] == mv]
        c = Counter(x["kind"] for x in r)
        keep = [x["tail_mean_ln_s"] for x in r if x["kind"] == "keeps going"]
        print(f"{mv}: {len(r)} tails: " + ", ".join(f"{n} {k}" for k, n in c.most_common())
              + (f"; keeping on at median {np.median(keep):.3f} ln/s" if keep else ""))
        for x in r:
            if x["kind"].startswith("turns round"):
                print(f"   {x['video']} #{x['shot']} {x['kind']} ({x['tail_mean_ln_s']:+.3f} ln/s), then {x['next']}")
    z = np.array([p["zoom_mean"] for p in pans])
    print(f"pan/tilt shots: {len(z)}, zoom in {np.mean(z > KEEP):.0%}, out {np.mean(z < -KEEP):.0%}, "
          f"median {np.median(z) * 29.97:+.3f} ln/s")
    if a.json:
        json.dump(dict(tails=rows, pans=pans), open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
