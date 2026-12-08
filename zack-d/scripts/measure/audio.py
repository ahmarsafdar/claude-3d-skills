#!/usr/bin/env python3
"""Audio measurements for one Short.

    .venv/bin/python -I scripts/audio.py VIDEO.mp4 CAPTIONS.json3 OUT.json [--spec OUT.png]

  loudness    integrated LUFS, LRA, true peak (ffmpeg ebur128)
  words       YouTube ASR word onsets (100 ms grid): count, words per minute over the
              speech span, gaps between onsets
  f0          narrator pitch: YIN on 40 ms windows, 60-400 Hz, voiced frames only
  bed         short-term level percentiles (dBFS, 50 ms RMS): p10 (bed / gaps) vs p50
  hf_events   onsets of 2-8 kHz energy bursts per second (whooshes, hits)
"""
import argparse
import json
import re
import subprocess

import numpy as np

SR = 16000


def pcm(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def ebur128(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    tail = r[r.rfind("Summary:"):]
    g = lambda k: float(re.search(k + r":\s+(-?[\d.]+)", tail).group(1))
    return dict(lufs=g("I"), lra=g("LRA"), true_peak=g("Peak"))


def yin_f0(x, sr=SR, win=640, hop=160, fmin=60, fmax=400, thr=0.15):
    taumin, taumax = int(sr / fmax), int(sr / fmin)
    f0 = []
    for s in range(0, len(x) - win - taumax, hop):
        fr = x[s:s + win + taumax].astype(np.float64)
        if np.sqrt(np.mean(fr[:win] ** 2)) < 0.01:
            f0.append(np.nan); continue
        d = np.array([np.sum((fr[:win] - fr[t:t + win]) ** 2) for t in range(taumax + 1)])
        cmnd = d.copy(); cmnd[0] = 1
        cmnd[1:] = d[1:] * np.arange(1, taumax + 1) / np.maximum(np.cumsum(d[1:]), 1e-12)
        cand = np.where(cmnd[taumin:] < thr)[0]
        if len(cand) == 0:
            f0.append(np.nan); continue
        t = cand[0] + taumin
        while t + 1 <= taumax and cmnd[t + 1] < cmnd[t]:
            t += 1
        f0.append(sr / t)
    return np.array(f0)


def words_from_json3(p):
    d = json.load(open(p))
    out = []
    for e in d.get("events", []):
        t0 = e.get("tStartMs", 0)
        for s in e.get("segs", []) or []:
            w = s.get("utf8", "").strip()
            if w and w != "\n":
                out.append((round((t0 + s.get("tOffsetMs", 0)) / 1000, 3), w))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("json3"); ap.add_argument("out"); ap.add_argument("--spec")
    a = ap.parse_args()
    x = pcm(a.video)
    res = dict(duration=round(len(x) / SR, 3), **ebur128(a.video))
    hop = SR // 20
    fr = x[: len(x) // hop * hop].reshape(-1, hop)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1)) + 1e-9)
    res["level_p10"], res["level_p50"], res["level_p90"] = [round(float(v), 1) for v in np.percentile(db, [10, 50, 90])]
    f0 = yin_f0(x[: SR * 60])
    v = f0[~np.isnan(f0)]
    if len(v):
        res["f0_med"] = round(float(np.median(v)), 1)
        res["f0_iqr"] = [round(float(q), 1) for q in np.percentile(v, [25, 75])]
        res["voiced_frac"] = round(float(len(v) / len(f0)), 2)
    # 2-8 kHz burst onsets
    n = 512
    spec = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, n)[::256] * np.hanning(n), axis=1))
    freqs = np.fft.rfftfreq(n, 1 / SR)
    hf = spec[:, (freqs >= 2000) & (freqs <= 8000)].sum(axis=1)
    hfdb = 20 * np.log10(hf + 1e-9)
    flux = np.maximum(np.diff(hfdb), 0)
    thr = np.percentile(flux, 98)
    peaks = [i for i in range(1, len(flux) - 1) if flux[i] >= thr and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]]
    ev, last = [], -1e9
    for i in peaks:
        t = (i + 1) * 256 / SR
        if t - last > 0.15:
            ev.append(round(t, 3)); last = t
    res["hf_onsets"] = ev
    res["hf_onsets_per_s"] = round(len(ev) / res["duration"], 2)
    res["hf_curve_db"] = [round(float(v), 1) for v in hfdb[::4]]   # ~64 ms steps
    w = words_from_json3(a.json3) if a.json3 and a.json3 != "-" else []
    res["words"] = w
    if len(w) > 3:
        span = w[-1][0] - w[0][0] + 0.35
        res["n_words"] = len(w)
        res["wpm_span"] = round(len(w) / span * 60, 1)
        gaps = np.diff([t for t, _ in w])
        res["gap_p50"], res["gap_p90"], res["gap_max"] = [round(float(q), 2) for q in np.percentile(gaps, [50, 90, 100])]
        res["first_word"], res["last_word"] = w[0][0], w[-1][0]
    if a.spec:
        import cv2
        S = 20 * np.log10(spec[:, freqs <= 8000].T + 1e-6)
        S = np.clip((S - S.max() + 80) / 80, 0, 1)[::-1]
        img = (S * 255).astype(np.uint8)
        img = cv2.resize(img, (min(2400, img.shape[1]), 300))
        cv2.imwrite(a.spec, cv2.applyColorMap(img, cv2.COLORMAP_MAGMA))
    json.dump(res, open(a.out, "w"))
    print(a.video, res["lufs"], "LUFS", res.get("wpm_span"), "wpm", res.get("f0_med"), "Hz")


if __name__ == "__main__":
    main()
