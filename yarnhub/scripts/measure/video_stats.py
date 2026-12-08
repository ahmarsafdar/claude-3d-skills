#!/usr/bin/env python3
"""The measuring tools that produced the reference numbers (yarnhub skill). ffmpeg + the standard library only, so the
same code measures a new film and the reference films, and the numbers compare like for like.

    python3 -I video_stats.py VIDEO [OUTDIR]      -> prints every measurement; with OUTDIR also writes measured.json

Functions (each returns plain dicts and lists):
    probe(video)                 fps, duration, width, height, codec, whether it has audio
    frame_rows(video)            per frame: (n, t, mad, luma, saturation) on a 32x18 thumbnail
    find_cuts(rows, fps)         hard cuts: a frame-difference peak of 12 or more that is over 3x the median of the
                                 6 frames each side plus 6, and over 1.8x both neighbours; cuts under 6 frames apart
                                 are merged (a muzzle flash is one cut at most). Hand-checked on a 20 s tank duel:
                                 13 of 14 real cuts found and one false cut on a flash, so counts are good to +-10 %
    shot_metrics(shots, fps, duration)   average and median shot, percentiles, the shot-length mix, long takes
    cuts_by_minute(shots, fps)   cuts in each whole minute
    palette(video)               brightness percentiles, saturation, hue families, shadow / mid / highlight tint (Lab)
    motion(video, shots, fps)    whole-picture motion per shot from ffmpeg's deshake search at 5 fps: speed in % of the
                                 frame width a second, classed still / slow drift / medium / fast / erratic.
                                 It cannot see a push-in and reads a moving subject as a moving camera: a hand check
                                 of 32 shots found about 2 in 3 moving where this says 1 in 2
    loudness(video)              integrated LUFS, loudness range, true peak, stretches of 0.5 s under -40 dB, and the
                                 side signal's level against the centre
"""
import colorsys
import json
import math
import os
import random
import re
import statistics as st
import subprocess
import sys
import tempfile

W, H = 32, 18


def probe(video):
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,r_frame_rate,width,height,codec_name,channels,sample_rate",
                        "-show_entries", "format=duration", "-of", "json", video], capture_output=True, text=True).stdout
    j = json.loads(o)
    v = next(s for s in j["streams"] if s.get("codec_type") == "video")
    a = next((s for s in j["streams"] if s.get("codec_type") == "audio"), None)
    n, d = v["r_frame_rate"].split("/")
    return dict(fps=float(n) / float(d), duration=float(j["format"]["duration"]), width=v["width"], height=v["height"],
                codec=v["codec_name"], audio=bool(a), channels=a.get("channels") if a else 0,
                sample_rate=int(a["sample_rate"]) if a else 0)


def frame_rows(video, fps):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-vf", f"scale={W}:{H}:flags=area", "-pix_fmt", "rgb24",
                          "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    fs = W * H * 3
    prev, rows, n = None, [], 0
    while True:
        buf = p.stdout.read(fs)
        if len(buf) < fs:
            break
        r, g, b = buf[0::3], buf[1::3], buf[2::3]
        npx = W * H
        y = (0.2126 * sum(r) + 0.7152 * sum(g) + 0.0722 * sum(b)) / npx
        sat = 0.0
        for i in range(0, npx, 2):
            mx, mn = max(r[i], g[i], b[i]), min(r[i], g[i], b[i])
            if mx:
                sat += (mx - mn) / mx
        sat /= (npx / 2)
        mad = 0.0 if prev is None else sum(abs(a - c) for a, c in zip(buf, prev)) / fs
        rows.append((n, n / fps, mad, y, sat))
        prev = buf
        n += 1
    p.wait()
    return rows


def find_cuts(rows, fps):
    mad = [r[2] for r in rows]
    n = len(mad)
    cuts = []
    for i in range(1, n - 1):
        m = mad[i]
        if m < 12:
            continue
        neigh = [mad[j] for j in range(max(0, i - 6), min(n, i + 7)) if j != i]
        if m > 3.0 * st.median(neigh) + 6 and m > 1.8 * max(mad[i - 1], mad[i + 1]):
            cuts.append(i)
    merged = []
    for c in cuts:
        if merged and c - merged[-1] < 6:
            continue
        merged.append(c)
    bounds = [0] + merged + [n]
    return merged, [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]


def repeats(rows):
    """Share of frames that repeat the one before (animation on twos or threes shows as 50 % or 67 %)."""
    if len(rows) < 2:
        return 0.0
    return sum(1 for r in rows[1:] if r[2] < 0.05) / (len(rows) - 1)


MIX = (("under_1", 0, 1), ("s1_2", 1, 2), ("s2_4", 2, 4), ("s4_8", 4, 8), ("over_8", 8, 1e9))


def shot_metrics(shots, fps, duration):
    lens = [(b - a) / fps for a, b in shots]
    ls = sorted(lens)

    def pct(q):
        return ls[min(len(ls) - 1, int(q * len(ls)))]
    long_starts = [a / fps for (a, b) in shots if (b - a) / fps > 8]
    return dict(shots=len(lens), asl=sum(lens) / len(lens), median=st.median(lens), p10=pct(0.10), p90=pct(0.90),
                longest=max(lens), cuts_per_min=60 * (len(lens) - 1) / duration,
                mix={k: sum(1 for x in lens if lo <= x < hi) / len(lens) for k, lo, hi in MIX},
                long_takes=len(long_starts), long_every_s=(duration / len(long_starts)) if long_starts else None,
                long_runtime_share=sum(x for x in lens if x > 8) / sum(lens))


def cuts_by_minute(shots, fps):
    cuts = [a / fps for a, _ in shots[1:]]
    if not shots:
        return []
    whole = int((shots[-1][1] / fps) // 60)
    return [sum(1 for c in cuts if m * 60 <= c < (m + 1) * 60) for m in range(whole)]


def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb2lab(r, g, b):
    R, G, B = _lin(r), _lin(g), _lin(b)
    X = (0.4124 * R + 0.3576 * G + 0.1805 * B) / 0.95047
    Y = (0.2126 * R + 0.7152 * G + 0.0722 * B)
    Z = (0.0193 * R + 0.1192 * G + 0.9505 * B) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(X), f(Y), f(Z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


HUES = ["red", "orange", "yellow", "lime", "green", "spring", "cyan", "azure", "blue", "violet", "magenta", "rose"]


def palette_of_raw(raw, pw, ph):
    """Colour statistics of raw rgb24 frames pw x ph (one a second in the reference measurements)."""
    fs = pw * ph * 3
    nf = len(raw) // fs
    random.seed(7)
    lum, sat, hueh, px, dark = [], [], [0.0] * 12, [], 0
    for fi in range(nf):
        fr = raw[fi * fs:(fi + 1) * fs]
        r_, g_, b_ = fr[0::3], fr[1::3], fr[2::3]
        n = len(r_)
        my = (0.2126 * sum(r_) + 0.7152 * sum(g_) + 0.0722 * sum(b_)) / n
        if my < 6:                       # near-black frames (cards, fades) stay out of the colour statistics
            dark += 1
            continue
        for i in range(0, n, 3):
            r, g, b = r_[i], g_[i], b_[i]
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            lum.append(0.2126 * r + 0.7152 * g + 0.0722 * b)
            sat.append(s)
            if s > 0.15 and v > 0.15:
                hueh[int(h * 12) % 12] += s * v
            if random.random() < 0.12:
                px.append((r, g, b))
    if not lum:
        return dict(frames=nf, dark_frames=dark)
    lum.sort()
    sat_mean = sum(sat) / len(sat)

    def pc(a, q):
        return a[min(len(a) - 1, int(q * len(a)))]
    labs = [rgb2lab(*p) for p in px]
    order = sorted(range(len(labs)), key=lambda i: labs[i][0])
    k10 = max(1, len(order) // 10)

    def mean(idx):
        return [round(sum(labs[i][k] for i in idx) / len(idx), 1) for k in range(3)]
    hs = sum(hueh) or 1
    return dict(frames=nf, dark_frames=dark,
                luma_pct={k: round(pc(lum, q) / 2.55, 1) for k, q in
                          (("p01", .01), ("p05", .05), ("p25", .25), ("p50", .5), ("p75", .75), ("p95", .95), ("p99", .99))},
                sat_mean=round(sat_mean, 3), hue_share={HUES[i]: round(hueh[i] / hs, 3) for i in range(12)},
                tint_shadows_Lab=mean(order[:k10]), tint_mids_Lab=mean(order[len(order) * 4 // 10:len(order) * 6 // 10]),
                tint_highlights_Lab=mean(order[-k10:]))


def palette(video, width, height, step_fps=1.0):
    pw, ph = (27, 48) if height > width else (48, 27)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", f"fps={step_fps},scale={pw}:{ph}:flags=area",
                          "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
    return palette_of_raw(raw, pw, ph)


def hue_families(hue_share):
    """The film's hue families: neighbouring hue bins joined (orange with yellow and red is the khaki-olive land look,
    cyan with azure the sea-and-sky look). Returns [(name, share)] largest first."""
    fam = {"warm (red-orange-yellow)": ("red", "orange", "yellow", "rose"), "green": ("lime", "green", "spring"),
           "cool (cyan-azure-blue)": ("cyan", "azure", "blue"), "violet-magenta": ("violet", "magenta")}
    out = [(k, sum(hue_share.get(h, 0.0) for h in hs)) for k, hs in fam.items()]
    return sorted(out, key=lambda kv: -kv[1])


def classify(V, A):
    if V is None:
        return "too short"
    if A >= 4 and V / A < 0.4:
        return "erratic/shake"
    if V < 1.0:
        return "static/locked"
    if V < 5:
        return "slow drift"
    if V < 15:
        return "medium move"
    return "fast move"


def motion(video, shots, fps, width, height, log=None):
    """[{dur, V, A, cls}] per shot. V is the steady picture drift in % of the frame width a second, A the mean step
    size (shake reads as a high A with a low V)."""
    sc, wide = ("270:480", 270) if height > width else ("480:270", 480)
    own = log is None
    if own:
        log = os.path.join(tempfile.mkdtemp(prefix="yh_motion_"), "deshake5.log")
    if not os.path.exists(log):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", video, "-vf",
                        f"fps=5,scale={sc},deshake=rx=64:ry=64:edge=1:filename={log}", "-an", "-f", "null", "-"],
                       capture_output=True)
    rows = []
    for ln in open(log):
        p = ln.strip().split(",")
        try:
            rows.append((float(p[0]), float(p[3]), float(p[6]), float(p[9])))
        except (ValueError, IndexError):
            pass
    res = []
    for a, b in shots:
        ta, tb = a / fps, b / fps
        i0, i1 = int(math.ceil(ta * 5 + 0.25)) + 1, int(math.floor(tb * 5 - 0.25))
        steps = [rows[i] for i in range(i0, i1 + 1) if 0 <= i < len(rows)]
        d = tb - ta
        if len(steps) < 2:
            res.append(dict(dur=round(d, 2), V=None, A=None, cls="too short"))
            continue
        mx = sum(s[0] for s in steps) / len(steps)
        my = sum(s[1] for s in steps) / len(steps)
        V = 100 * math.hypot(mx, my) / wide * 5
        A = 100 * sum(math.hypot(s[0], s[1]) for s in steps) / len(steps) / wide * 5
        res.append(dict(dur=round(d, 2), V=round(V, 2), A=round(A, 2), cls=classify(V, A)))
    return res


def motion_summary(mo):
    n = len(mo) or 1
    share = {}
    for m in mo:
        share[m["cls"]] = share.get(m["cls"], 0) + 1 / n
    slow = sorted(m["V"] for m in mo if m["cls"] == "slow drift")
    return dict(share={k: round(v, 3) for k, v in share.items()},
                still=round(share.get("static/locked", 0.0), 3),
                slow_drift_median=round(st.median(slow), 2) if slow else None)


def loudness(video):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-vn", "-af", "ebur128=peak=true", "-f",
                        "null", "-"], capture_output=True, text=True).stderr
    s = r[r.rfind("Summary:"):]

    def grab(pat):
        m = re.search(pat, s)
        return float(m.group(1)) if m and m.group(1) != "-inf" else None
    out = dict(lufs=grab(r"I:\s+(-?[\d.]+|-inf) LUFS"), lra=grab(r"LRA:\s+([\d.]+) LU"),
               true_peak=grab(r"Peak:\s+(-?[\d.]+|-inf) dBFS"))
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-vn", "-af", "silencedetect=noise=-40dB:d=0.5",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    out["silences"] = [(float(a), float(b)) for a, b in
                       re.findall(r"silence_end: ([\d.]+) \| silence_duration: ([\d.]+)", r)]
    # the side signal against the centre: a near-mono mix reads about -15 dB
    lv = {}
    for name, expr in (("mid", "pan=mono|c0=0.5*c0+0.5*c1"), ("side", "pan=mono|c0=0.5*c0-0.5*c1")):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-vn", "-af",
                            f"aformat=channel_layouts=stereo,{expr},volumedetect", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
        m = re.search(r"mean_volume: (-?[\d.]+) dB", r)
        lv[name] = float(m.group(1)) if m else None
    out["side_vs_mid_db"] = round(lv["side"] - lv["mid"], 1) if lv["mid"] is not None and lv["side"] is not None else None
    return out


def measure(video, keep=None, with_motion=True):
    """Everything about one video, as style_check.py and build_reference.py read it."""
    p = probe(video)
    rows = frame_rows(video, p["fps"])
    cuts, shots = find_cuts(rows, p["fps"])
    dur = len(rows) / p["fps"]
    out = dict(video=os.path.abspath(video), **p, frames=len(rows), repeat_share=round(repeats(rows), 4), cuts=cuts,
               shots=shots, edit=shot_metrics(shots, p["fps"], dur), by_minute=cuts_by_minute(shots, p["fps"]),
               palette=palette(video, p["width"], p["height"]))
    if with_motion:
        mo = motion(video, shots, p["fps"], p["width"], p["height"],
                    log=os.path.join(keep, "deshake5.log") if keep else None)
        out["motion"] = motion_summary(mo)
        out["motion_shots"] = mo
    if p["audio"]:
        out["sound"] = loudness(video)
    if keep:
        os.makedirs(keep, exist_ok=True)
        json.dump(out, open(os.path.join(keep, "measured.json"), "w"), indent=1)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    keep = sys.argv[2] if len(sys.argv) > 2 else None
    if keep:
        os.makedirs(keep, exist_ok=True)
    m = measure(sys.argv[1], keep)
    e = m["edit"]
    print(f"{os.path.basename(sys.argv[1])}: {m['width']}x{m['height']} {m['fps']:g} fps, {m['frames']} frames, "
          f"{m['frames'] / m['fps']:.1f} s")
    print(f"  shots {e['shots']}, average {e['asl']:.2f} s, median {e['median']:.2f} s, {e['cuts_per_min']:.1f} cuts a "
          f"minute, mix " + ", ".join(f"{k} {100 * v:.0f}%" for k, v in e["mix"].items()))
    print("  picture", json.dumps(m["palette"].get("luma_pct")), "saturation", m["palette"].get("sat_mean"))
    if "motion" in m:
        print("  motion", json.dumps(m["motion"]))
    if "sound" in m:
        print("  sound", json.dumps({k: v for k, v in m["sound"].items() if k != "silences"}),
              f"{len(m['sound']['silences'])} silent stretches")
