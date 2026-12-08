#!/usr/bin/env python3
"""Shot segmentation and per-shot camera motion from analyze_video.py output.

    .venv/bin/python -I scripts/shots.py ref/analysis/ID.npz [--json OUT] [--print]

Transitions it finds (frame i is the first frame of the new shot):
  cut       one-frame content change that the tracker cannot follow
  jumpcut   one-frame content change but the background still tracks (same camera move,
            time jump: e.g. the crowd/sign montage in the 9/11 Short)
  dissolve  3-12 frames that are a blend of the frames either side
  whip      a run of motion-blurred / untrackable frames whose two ends show different
            content (a hidden cut or a whip pan to a new framing)
Exact duplicate frames (clips retimed in the edit without frame blending) are found
and reported but never count as transitions.

Camera motion per shot comes from the per-frame similarity transforms (caption band
masked) integrated over the shot's trackable frames.
"""
import argparse
import json

import cv2
import numpy as np

BAND_ROWS = np.r_[0:44, 57:64]          # 36x64 thumbnail rows outside the caption band


def thumbs_lab(th):
    f = th.astype(np.float32) / 255.0
    return np.array([cv2.cvtColor(t, cv2.COLOR_RGB2Lab)[BAND_ROWS] for t in f])


def dist(a, b):
    return float(np.abs(a - b).mean())


def detect(d):
    lab = thumbs_lab(d["thumb"])
    n = len(lab)
    D = np.r_[np.nan, np.abs(lab[1:] - lab[:-1]).mean(axis=(1, 2, 3))]
    sim, sharp = d["sim"], d["sharp"]
    dup = D < 0.15
    linked = (sim[:, 5] >= 20) & (sim[:, 4] >= 0.3)
    linked[0] = True
    # local sharpness reference: 85th percentile over +-30 frames
    ref = np.array([np.percentile(sharp[max(0, i - 30):i + 31], 85) for i in range(n)])
    blurry = sharp < 0.30 * ref

    def base(i, k=4):
        v = [D[j] for j in range(i - k, i + k + 1) if j != i and 1 <= j < n and not dup[j]]
        return float(np.median(v)) if v else 0.0

    events = []
    # 1. one-frame spikes
    for i in range(2, n - 1):
        if dup[i] or D[i] < 4.0:
            continue
        b = base(i)
        if D[i] >= 2.5 * max(b, 0.8) and D[i] >= max(D[i - 1], D[i + 1]):
            events.append(dict(f=i, type="jumpcut" if linked[i] else "cut", D=round(float(D[i]), 2),
                               ratio=round(float(D[i] / max(b, 0.8)), 2)))
    taken = {e["f"] for e in events}

    # 2. runs of broken links (blur, whips, dissolves)
    bad = (~linked) | blurry
    bad[dup] = False
    i = 1
    runs = []
    while i < n:
        if bad[i]:
            j = i
            while j + 1 < n and (bad[j + 1] or dup[j + 1]):
                j += 1
            runs.append((i, j))
            i = j + 1
        else:
            i += 1
    for a, b in runs:
        if b - a + 1 < 2 or any(a <= f <= b + 1 for f in taken):
            continue
        pre, post = a - 1, min(b + 1, n - 1)
        while pre > 0 and dup[pre]:
            pre -= 1
        change = dist(lab[pre], lab[post])
        if change < 10.0:
            continue
        # blend test on the middle frame
        m = (a + b) // 2
        best = min(dist(lab[m], al * lab[pre] + (1 - al) * lab[post]) for al in np.linspace(0.15, 0.85, 15))
        ends = min(dist(lab[m], lab[pre]), dist(lab[m], lab[post]))
        sharp_mid = float(np.median(sharp[a:b + 1]) / max(np.median(ref[a:b + 1]), 1e-6))
        if best < 0.55 * ends and 3 <= b - a + 1 <= 14 and sharp_mid > 0.15:
            typ = "dissolve"
        elif sharp_mid <= 0.35:
            typ = "whip"
        else:
            continue
        # the new shot starts where the content stops looking like the old frame
        start = a + int(np.argmax([dist(lab[k], lab[pre]) > dist(lab[k], lab[post]) for k in range(a, min(b + 2, n))]))
        events.append(dict(f=int(start), type=typ, run=[int(a), int(b)], change=round(change, 2),
                           sharp_mid=round(sharp_mid, 2)))
    # 3. dissolves that keep the tracker linked: a sharpness dip between two sharp, different
    #    frames, the middle frame a blend of the two ends
    K = 5
    cand = []
    for i in range(K, n - K):
        if any(abs(i - e["f"]) < 6 for e in events):
            continue
        ends_sharp = min(sharp[i - K], sharp[i + K])
        if sharp[i] > 0.6 * ends_sharp or dist(lab[i - K], lab[i + K]) < 7.0:
            continue
        best = min(dist(lab[i], al * lab[i - K] + (1 - al) * lab[i + K]) for al in np.linspace(0.15, 0.85, 15))
        ends = min(dist(lab[i], lab[i - K]), dist(lab[i], lab[i + K]))
        if best < 0.5 * ends:
            cand.append(i)
    groups = []
    for i in cand:
        if groups and i - groups[-1][-1] <= 2:
            groups[-1].append(i)
        else:
            groups.append([i])
    for g in groups:
        c = min(g, key=lambda i: sharp[i])
        events.append(dict(f=int(c), type="dissolve", run=[int(g[0]), int(g[-1])],
                           change=round(dist(lab[c - K], lab[c + K]), 2)))
    events.sort(key=lambda e: e["f"])
    # merge events closer than 4 frames (keep the stronger kind)
    rank = {"cut": 3, "dissolve": 2, "whip": 1, "jumpcut": 0}
    merged = []
    for e in events:
        if merged and e["f"] - merged[-1]["f"] < 4:
            if rank[e["type"]] > rank[merged[-1]["type"]]:
                merged[-1] = e
            continue
        merged.append(e)
    return merged, D, dup, linked, blurry


def shot_motion(d, a, b, dup, linked, blurry):
    """Integrate camera motion over frames a..b-1 (a = first frame of the shot)."""
    W, H = [int(x) for x in d["size"]]
    fps = float(d["fps"])
    sim = d["sim"]
    idx = [i for i in range(a + 1, b) if linked[i] and not dup[i] and not np.isnan(sim[i, 0])]
    nfr = b - a
    out = dict(start=a, end=b, dur=round(nfr / fps, 3), frames=nfr, tracked=len(idx),
               blur_frac=round(float(blurry[a:b].mean()), 2), dup_frames=int(dup[a + 1:b].sum()))
    if len(idx) < max(4, 0.3 * (nfr - 1)):
        out["move"] = "untracked"
        return out
    s = np.log(sim[idx, 0])
    tx, ty, rot = sim[idx, 2] / W, sim[idx, 3] / W, np.degrees(sim[idx, 1])
    # cumulative, scaled to the whole shot length (untracked frames assumed like their neighbours)
    k = (nfr - 1 - int(dup[a + 1:b].sum())) / len(idx)
    Z, X, Y, R = s.sum() * k, tx.sum() * k, ty.sum() * k, rot.sum() * k
    secs = (nfr - 1) / fps
    out.update(zoom_total=round(float(np.exp(Z)), 4), pan_x=round(float(X), 4), pan_y=round(float(Y), 4),
               roll_deg=round(float(R), 2),
               zoom_rate=round(float(Z / secs), 4), pan_rate_x=round(float(X / secs), 4),
               pan_rate_y=round(float(Y / secs), 4))
    # image-space speed: mean displacement of a grid point, % of frame width per second
    gx, gy = np.meshgrid(np.linspace(-0.5, 0.5, 5) * W, np.linspace(-0.5, 0.5, 9) * H)
    rr = np.hypot(gx, gy).mean()
    sp = np.hypot(np.hypot(tx, ty) * W, np.abs(s) * rr) / W * fps
    out["speed_med"] = round(float(np.median(sp)), 4)
    # what dominates: zoom-induced vs pan-induced displacement
    zdisp, pdisp = abs(Z) * rr / W, float(np.hypot(X, Y))
    moving = max(zdisp, pdisp) > 0.02 or abs(R) > 1.0
    if not moving:
        out["move"] = "static"
    elif zdisp >= pdisp:
        out["move"] = "push_in" if Z > 0 else "pull_out"
    else:
        out["move"] = ("pan_left" if X > 0 else "pan_right") if abs(X) >= abs(Y) else ("tilt_up" if Y > 0 else "tilt_down")
    out["zdisp"], out["pdisp"] = round(zdisp, 4), round(pdisp, 4)
    # velocity profile of the dominant component over the shot (thirds)
    comp = np.abs(s) * rr / W if zdisp >= pdisp else np.hypot(tx, ty)
    if moving and len(comp) >= 9:
        t3 = np.array_split(comp, 3)
        m = comp.mean()
        out["vel_thirds"] = [round(float(x.mean() / m), 2) for x in t3]
    out["shake_px"] = None
    if len(idx) >= 15:
        # high-pass of the per-frame centre shift (px at 1080 wide), 9-frame moving average removed
        v = np.hypot(sim[idx, 2], sim[idx, 3]) * (1080 / W)
        hp = v - np.convolve(v, np.ones(9) / 9, mode="same")
        out["shake_px"] = round(float(np.std(hp[4:-4])), 2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("npz"); ap.add_argument("--json"); ap.add_argument("--print", action="store_true")
    a = ap.parse_args()
    d = np.load(a.npz)
    fps = float(d["fps"])
    events, D, dup, linked, blurry = detect(d)
    n = len(D)
    bounds = [0] + [e["f"] for e in events] + [n]
    shots = [shot_motion(d, bounds[i], bounds[i + 1], dup, linked, blurry) for i in range(len(bounds) - 1)]
    for i, s in enumerate(shots):
        s["in"] = events[i - 1]["type"] if i else "start"
    res = dict(fps=fps, frames=n, dur=round(n / fps, 3), events=events, shots=shots,
               dup_frames=int(dup.sum()), dup_runs=None)
    if a.print:
        for e in events:
            print(f"  {e['f']:5d} {e['f']/fps:6.2f}s {e['type']:8s} {json.dumps({k: v for k, v in e.items() if k not in ('f', 'type')})}")
        print(f"{len(shots)} shots, median {np.median([s['dur'] for s in shots]):.2f}s")
    if a.json:
        json.dump(res, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
