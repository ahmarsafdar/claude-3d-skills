#!/usr/bin/env python3
"""Measure one camera move's curve over a frame range and fit easing models to it.

    .venv/bin/python -I scripts/curves.py NPZ A B [--comp zoom|x|y|rot|auto] [--json OUT]

Per frame i in (A, B]: the similarity transform i-1 -> i (caption band masked). Duplicate
frames (retimed clips) are dropped and the time axis is rebuilt from the unique frames, so
the curve is the move as rendered, before the editor's retime.
Progress p(u) = cumulative component / total, u = normalised time. Models fitted:
linear, ease-out quad/cubic/quart/expo, ease-in quad/cubic, ease-in-out sine/cubic, and a
free cubic Bezier (x1, y1, x2, y2) like CSS/After Effects.
"""
import argparse
import json

import numpy as np
from scipy.optimize import least_squares

MODELS = {
    "linear": lambda u: u,
    "out_quad": lambda u: 1 - (1 - u) ** 2,
    "out_cubic": lambda u: 1 - (1 - u) ** 3,
    "out_quart": lambda u: 1 - (1 - u) ** 4,
    "out_expo": lambda u: (1 - 2 ** (-10 * u)) / (1 - 2 ** -10),
    "in_quad": lambda u: u ** 2,
    "in_cubic": lambda u: u ** 3,
    "inout_sine": lambda u: (1 - np.cos(np.pi * u)) / 2,
    "inout_cubic": lambda u: np.where(u < 0.5, 4 * u ** 3, 1 - (-2 * u + 2) ** 3 / 2),
}


def bezier_y(u, x1, y1, x2, y2):
    """y on a CSS cubic-bezier(x1,y1,x2,y2) at x=u (Newton on x(s))."""
    s = u.copy()
    for _ in range(30):
        x = 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s ** 2 * x2 + s ** 3
        dx = 3 * (1 - s) ** 2 * x1 + 6 * (1 - s) * s * (x2 - x1) + 3 * s ** 2 * (1 - x2)
        s = np.clip(s - (x - u) / np.maximum(dx, 1e-6), 0, 1)
    return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s ** 2 * y2 + s ** 3


def measure(d, A, B, comp="auto"):
    sim = d["sim"]
    W = float(d["size"][0])
    th = d["thumb"].astype(np.int16)
    fps = float(d["fps"])
    rows = []
    for i in range(A + 1, B + 1):
        dup = np.abs(th[i] - th[i - 1]).mean() < 0.15
        if dup:
            continue
        rows.append([i, np.log(sim[i, 0]), sim[i, 2] / W, sim[i, 3] / W, np.degrees(sim[i, 1]), sim[i, 5], sim[i, 4]])
    r = np.array(rows, float)
    ok = ~np.isnan(r[:, 1])
    # fill untracked frames by linear interpolation in unique-frame index
    for c in (1, 2, 3, 4):
        r[~ok, c] = np.interp(np.nonzero(~ok)[0], np.nonzero(ok)[0], r[ok, c]) if ok.sum() >= 2 else 0
    tot = {"zoom": r[:, 1].sum(), "x": r[:, 2].sum(), "y": r[:, 3].sum(), "rot": r[:, 4].sum()}
    if comp == "auto":
        rr = 0.5 * np.hypot(1, 16 / 9) / 1  # radius of frame corners in frame widths
        mag = {"zoom": abs(tot["zoom"]) * rr, "x": abs(tot["x"]), "y": abs(tot["y"]), "rot": 0}
        comp = max(mag, key=mag.get)
    col = {"zoom": 1, "x": 2, "y": 3, "rot": 4}[comp]
    v = r[:, col]
    cum = np.r_[0, np.cumsum(v)]
    n = len(v)
    u = np.linspace(0, 1, n + 1)
    p = cum / cum[-1] if abs(cum[-1]) > 1e-9 else cum
    fits = {k: float(np.sqrt(np.mean((f(u) - p) ** 2))) for k, f in MODELS.items()}
    bz = least_squares(lambda q: bezier_y(u, *q) - p, [0.3, 0.3, 0.7, 0.7],
                       bounds=([0, -0.5, 0, -0.5], [1, 1.5, 1, 1.5]))
    fits["bezier"] = float(np.sqrt(np.mean(bz.fun ** 2)))
    # exponential velocity decay fit on |v| (crash zooms): v = v0 * exp(-t/tau)
    t = np.arange(n) / fps
    av = np.abs(v)
    tau = None
    if n >= 5 and av[0] > 0 and (av > 0).all():
        k, c0 = np.polyfit(t, np.log(av), 1)
        tau = float(-1 / k) if k < 0 else None
    return dict(range=[A, B], unique_frames=n, fps=fps, comp=comp, total=float(cum[-1]),
                totals={k: float(x) for k, x in tot.items()},
                duration_s=round(n / fps, 3), per_frame=[round(float(x), 5) for x in v],
                tracked=int(ok.sum()), rmse=fits, best=min(fits, key=fits.get),
                bezier=[round(float(x), 3) for x in bz.x], vel_tau_s=tau,
                vel_thirds=[round(float(x.mean() / max(av.mean(), 1e-12)), 2) for x in np.array_split(av, 3)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("npz"); ap.add_argument("A", type=int); ap.add_argument("B", type=int)
    ap.add_argument("--comp", default="auto"); ap.add_argument("--json")
    a = ap.parse_args()
    res = measure(np.load(a.npz), a.A, a.B, a.comp)
    show = {k: v for k, v in res.items() if k != "per_frame"}
    print(json.dumps(show, indent=1))
    print("per-frame:", " ".join(f"{x:+.4f}" for x in res["per_frame"]))
    if a.json:
        json.dump(res, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
