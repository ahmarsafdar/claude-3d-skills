"""Sound helpers the cue-stem builder, the mix and the style check share (yarnhub skill; numpy and ffmpeg, scipy
when it is there). Everything is 48 kHz stereo float32 in memory."""
import json
import os
import re
import subprocess

import numpy as np

SR = 48000
HOP = SR // 10                      # loudness is read every 100 ms
AAC_MARGIN = 0.8                    # dB the WAV's true peak stays under the delivered limit (AAC adds about 0.7)
NOMINAL = -23.0                     # LUFS: where a cue marked 0 dB sits in the effects stem (the mix moves that
                                    # level onto the narrator's speaking loudness)
# ITU-R BS.1770 K-weighting at 48 kHz: a high shelf, then a high-pass (second-order sections)
_K48 = np.array([[1.53512485958697, -2.69169618940638, 1.19839281085285, 1.0, -1.69065929318241, 0.73248077421585],
                 [1.0, -2.0, 1.0, 1.0, -1.99004745483398, 0.99007225036621]])


def db(x):
    return 20.0 * np.log10(np.maximum(np.abs(x), 1e-12))


def lin(d):
    return float(10.0 ** (d / 20.0))


def load(path, sr=SR):
    """Any audio (or a video's sound) as float32 (n, 2) at `sr`."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise SystemExit(f"cannot read the sound of {path}: {r.stderr.decode(errors='replace').strip()[:200]}")
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).copy()


def save(path, x, sr=SR):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    x = np.ascontiguousarray(np.clip(x, -1.0, 1.0), dtype=np.float32)
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", str(sr), "-i", "-",
                        "-c:a", "pcm_s24le", path], input=x.tobytes(), capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"cannot write {path}: {r.stderr.decode(errors='replace').strip()[:200]}")
    return path


def fit(x, n):
    """Exactly n samples: trimmed, or padded with silence."""
    if len(x) >= n:
        return x[:n].copy()
    return np.concatenate([x, np.zeros((n - len(x), 2), np.float32)])


def loudness(path):
    """EBU R128 of a file: integrated LUFS, loudness range LU, true peak dBTP."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f",
                        "null", "-"], capture_output=True, text=True).stderr
    s = r[r.rfind("Summary:"):]

    def grab(pat):
        m = re.search(pat, s)
        return float(m.group(1)) if m and m.group(1) != "-inf" else float("-inf")
    return dict(I=grab(r"I:\s+(-?[\d.]+|-inf) LUFS"), LRA=grab(r"LRA:\s+(-?[\d.]+|-inf) LU"),
                TP=grab(r"Peak:\s+(-?[\d.]+|-inf) dBFS"))


def rms_db(x):
    return float(10.0 * np.log10(max(float(np.mean(x.astype(np.float64) ** 2)), 1e-20)))


def active_db(x, win=0.4, pct=None, floor=-50.0, sr=SR):
    """The level of a sound while it sounds: the RMS of its windows over `floor` dBFS (or their pct-th percentile)."""
    n = max(1, int(win * sr))
    m = (x.astype(np.float64) ** 2).mean(axis=1)
    k = len(m) // n
    if k == 0:
        return rms_db(x)
    w = 10.0 * np.log10(np.maximum(m[:k * n].reshape(k, n).mean(axis=1), 1e-20))
    w = w[w > floor]
    if not len(w):
        return -120.0
    if pct is not None:
        return float(np.percentile(w, pct))
    return float(10.0 * np.log10(np.mean(10.0 ** (w / 10.0))))


def momentary(x):
    """EBU R128 momentary loudness, LUFS, one value every 100 ms: K-weighted (plain level without scipy), a 400 ms
    window ending with each 100 ms hop: the measure ffmpeg's ebur128 prints as M, which the cinematic skill's
    sfx_check.py reads the voice and the stems in."""
    k = len(x) // HOP
    if k == 0:
        return np.zeros(0)
    try:
        from scipy.signal import sosfilt
    except ImportError:
        sosfilt = None
    e = np.zeros(k)
    zi = np.zeros((2, 2, x.shape[1]))
    block = HOP * 600                                   # a minute at a time: the filter works in float64
    for a in range(0, k * HOP, block):
        seg = x[a:min(k * HOP, a + block)].astype(np.float64)
        if sosfilt is not None:
            seg, zi = sosfilt(_K48, seg, axis=0, zi=zi)
        e[a // HOP:a // HOP + len(seg) // HOP] = (seg ** 2).sum(axis=1).reshape(-1, HOP).sum(axis=1)
    c = np.concatenate([[0.0], np.cumsum(e)])
    i = np.arange(k)
    lo = np.maximum(0, i - 3)
    return -0.691 + 10.0 * np.log10(np.maximum((c[i + 1] - c[lo]) / ((i + 1 - lo) * HOP), 1e-12))


def levels(x):
    """A sound's loudness two ways: the median of its momentary loudness while it sounds (over -50 LUFS), and its
    loudest 400 ms. Sounds shorter than 0.4 s are measured with silence after them."""
    if len(x) < 4 * HOP:
        x = np.concatenate([x, np.zeros((4 * HOP - len(x), x.shape[1]), np.float32)])
    m = momentary(x)
    act = m[m > -50.0]
    return dict(median=float(np.median(act)) if len(act) else -120.0, max=float(m.max()), m=m)


def hop_gain(x, g_db):
    """x with a gain in dB given every 100 ms, eased from one value to the next."""
    centres = (np.arange(len(g_db)) + 0.5) * HOP
    out = np.empty_like(x)
    block = HOP * 600
    for a in range(0, len(x), block):
        b = min(len(x), a + block)
        g = np.interp(np.arange(a, b), centres, g_db)
        out[a:b] = x[a:b] * np.power(10.0, g / 20.0).astype(np.float32)[:, None]
    return out


def hold_under(stem, voice_m, speech, limit_db, run=3, tries=6):
    """Keep a stem from covering the voice. Wherever it stays within limit_db of his momentary loudness for `run`
    hops (0.3 s) or more while he speaks, which is what sfx_check.py flags as MASK, it is taken down to 1 dB clear
    of that; everything else is left alone. voice_m is the voice's momentary loudness and speech the hops he speaks
    in. Returns the stem and the dB taken off in each 100 ms (0 where nothing was)."""
    k = len(voice_m)
    total = np.zeros(k)
    out = stem
    for _ in range(tries):
        m = momentary(out)[:k]
        d = np.full(k, -np.inf)
        d[:len(m)] = np.where(speech[:len(m)], m - voice_m[:len(m)], -np.inf)
        near = d >= -(limit_db + 0.3)
        need = np.zeros(k)
        i = 0
        while i < k:
            if not near[i]:
                i += 1
                continue
            j = i
            while j < k and near[j]:
                j += 1
            if j - i >= run:
                need[i:j] = -(d[i:j] + limit_db + 1.0)             # what the 400 ms ending at each hop must lose
            i = j
        if not need.any():
            break
        g = np.zeros(k)
        for s in range(4):                                          # that window is the hop and the three before it
            g[:k - s] = np.minimum(g[:k - s], need[s:])
        gp = np.concatenate([[g[0]], g, [g[-1]]])                   # and a hop either side, for the easing
        g = np.minimum(np.minimum(gp[:-2], gp[1:-1]), gp[2:])
        total += g
        out = hop_gain(out, g)
    return out, total


def ramp(n, a, b):
    return np.linspace(a, b, max(1, n), dtype=np.float32)


def fade(x, t_in=0.005, t_out=0.03, sr=SR):
    x = x.copy()
    a, b = min(len(x), int(t_in * sr)), min(len(x), int(t_out * sr))
    if a > 1:
        x[:a] *= ramp(a, 0.0, 1.0)[:, None]
    if b > 1:
        x[-b:] *= ramp(b, 1.0, 0.0)[:, None]
    return x


def spans_env(spans, n, attack=0.10, release=0.40, bridge=0.40, pre=0.06, post=0.12, sr=SR):
    """An envelope that is 1 inside the spans [(t0, t1)] and eases to 0 outside them: gaps under `bridge` seconds
    are held (a bed must not swell in the middle of a sentence)."""
    spans = sorted((max(0.0, a - pre), b + post) for a, b in spans if b > a)
    merged = []
    for a, b in spans:
        if merged and a - merged[-1][1] < bridge:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    env = np.zeros(n, np.float32)
    na, nr = int(attack * sr), int(release * sr)
    for a, b in merged:
        i0, i1 = int(a * sr), min(n, int(b * sr))
        if i1 <= 0 or i0 >= n:
            continue
        s = max(0, i0 - na)
        env[s:max(s, i0)] = np.maximum(env[s:max(s, i0)], ramp(max(s, i0) - s, 0.0, 1.0)[:max(s, i0) - s])
        env[max(0, i0):i1] = 1.0
        e = min(n, i1 + nr)
        env[i1:e] = np.maximum(env[i1:e], ramp(e - i1, 1.0, 0.0)[:e - i1])
    return env, merged


def band(x, lo, hi, sr=SR, order=2):
    """x through a band-pass (or a high-pass when hi is None, a low-pass when lo is None); None without scipy."""
    try:
        from scipy.signal import butter, sosfiltfilt
    except ImportError:
        return None
    if lo and hi:
        sos = butter(order, [lo, hi], btype="bandpass", fs=sr, output="sos")
    elif lo:
        sos = butter(order, lo, btype="highpass", fs=sr, output="sos")
    else:
        sos = butter(order, hi, btype="lowpass", fs=sr, output="sos")
    return sosfiltfilt(sos, x, axis=0).astype(np.float32)


def attack_at(x, under_peak_db=30.0):
    """The sample where a sound starts: the first one within under_peak_db of its peak (library files often carry
    70-250 ms of lead silence, and a shot placed on its file's first sample lands late)."""
    m = np.abs(x).max(axis=1)
    pk = float(m.max()) if len(m) else 0.0
    if pk <= 0:
        return 0
    return int(np.argmax(m >= pk * lin(-under_peak_db)))


def pan(x, p):
    """Constant-power pan, p from -1 (left) to +1 (right), of a sound folded to the middle first when p is not 0."""
    if abs(p) < 1e-3:
        return x
    mono = x.mean(axis=1)
    a = (p + 1.0) * np.pi / 4.0
    return np.stack([mono * np.cos(a) * np.sqrt(2.0), mono * np.sin(a) * np.sqrt(2.0)], axis=1).astype(np.float32)


def quiet_runs(x, under_db=-40.0, least=0.5, win=0.05, sr=SR):
    """[(t0, t1)] where the sound stays under `under_db` dBFS for `least` seconds or more (50 ms windows)."""
    n = int(win * sr)
    k = len(x) // n
    if k == 0:
        return []
    lv = 10.0 * np.log10(np.maximum((x[:k * n].astype(np.float64) ** 2).mean(axis=1).reshape(k, n).mean(axis=1), 1e-20))
    out, start = [], None
    for i, q in enumerate(list(lv < under_db) + [False]):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) * win >= least:
                out.append((round(start * win, 2), round(i * win, 2)))
            start = None
    return out


def side_vs_mid(x):
    mid, side = (x[:, 0] + x[:, 1]) / 2.0, (x[:, 0] - x[:, 1]) / 2.0
    return rms_db(side) - rms_db(mid)


def band_levels(x, edges=((20, 60), (60, 250), (250, 2000), (2000, 6000), (6000, 16000)), sr=SR):
    """Level of each band against the whole, dB, from one long spectrum of the mono sum."""
    mono = x.mean(axis=1).astype(np.float64)
    if len(mono) < sr:
        return {}
    seg = 1 << 15
    k = len(mono) // seg
    if k == 0:
        return {}
    win = np.hanning(seg)
    p = np.zeros(seg // 2 + 1)
    for i in range(k):
        p += np.abs(np.fft.rfft(mono[i * seg:(i + 1) * seg] * win)) ** 2
    f = np.fft.rfftfreq(seg, 1.0 / sr)
    tot = p[(f >= 20) & (f <= 16000)].sum() + 1e-30
    return {f"{a}-{b}": round(float(10.0 * np.log10(p[(f >= a) & (f < b)].sum() / tot + 1e-30)), 1) for a, b in edges}


def _loudnorm_measure(path, lufs, tp):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", f"loudnorm=I={lufs}:TP={tp}:LRA=7:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    return json.loads(r[r.rfind("{"):r.rfind("}") + 1])


def _limit(src, dst, gain_db, ceiling_db):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af",
                    f"volume={gain_db:.2f}dB,aresample=192000,"
                    f"alimiter=limit={10 ** (ceiling_db / 20):.4f}:attack=1:release=60:level=disabled,aresample={SR}",
                    "-ar", str(SR), "-c:a", "pcm_s24le", dst], check=True)


def _to_target(body, dst, g, ceil, lufs):
    """Gain into the limiter, tuned until the loudness reads the target. Returns the gain it took."""
    for _ in range(8):
        _limit(body, dst, g, ceil)
        i2 = loudness(dst)["I"]
        if abs(i2 - lufs) <= 0.1:
            break
        g += lufs - i2
    return g


def master(src, dst, lufs, tp, log=print):
    """Master a WAV to `lufs` with its true peak AAC_MARGIN under `tp` (so the encoded film stays under tp).
    1. One linear gain when the peaks allow it.
    2. Else the gain goes into a limiter run at four times the sample rate: only the peaks come down, so the balance
       and the loudness range stay as the mix set them.
    3. When that limiter would have to work on the body of the sound, not only its peaks (it costs more than 1.5 dB
       of loudness), a dynamic loudnorm pass goes first and the limiter only trims: the way the user's zack-d skill
       masters its loud Shorts. The result says which way it went and how hard the mix was squeezed."""
    ceil = tp - AAC_MARGIN
    m0 = loudness(src)
    if m0["I"] == float("-inf"):
        raise SystemExit(f"{src} is silent: nothing to master")
    g0 = lufs - m0["I"]
    over = m0["TP"] + g0 - ceil
    squeezed = 0.0
    if over <= -0.2:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", f"volume={g0:.2f}dB",
                        "-ar", str(SR), "-c:a", "pcm_s24le", dst], check=True)
        way, how = "linear", f"one linear gain, {g0:+.1f} dB"
    else:
        g = _to_target(src, dst, g0, ceil, lufs)
        squeezed = g - g0
        way = "limiter"
        how = (f"{g:+.1f} dB into a true-peak limiter at {ceil:.1f} dBTP: the peaks stood {over:.1f} dB over it and "
               f"come down, the balance stays")
        if squeezed > 1.5:
            dyn = dst + ".dyn.wav"
            m = _loudnorm_measure(src, lufs, ceil + 0.3)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af",
                            f"loudnorm=I={lufs}:TP={ceil + 0.3}:LRA=7:measured_I={m['input_i']}:"
                            f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
                            f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=false,"
                            f"aresample={SR}", "-ar", str(SR), "-c:a", "pcm_s24le", dyn], check=True)
            g2 = _to_target(dyn, dst, lufs - loudness(dyn)["I"], ceil, lufs)
            os.remove(dyn)
            way = "dynamic"
            how = (f"the limiter alone would have cost {squeezed:.1f} dB of loudness, so a dynamic loudnorm pass went "
                   f"first, then {g2:+.1f} dB into the limiter at {ceil:.1f} dBTP")
    m1 = loudness(dst)
    m1.update(way=way, squeezed_db=round(squeezed, 1), before=m0)
    log(f"master: {m0['I']:.1f} LUFS / {m0['TP']:.1f} dBTP, range {m0['LRA']:.1f} LU -> {m1['I']:.1f} LUFS / "
        f"{m1['TP']:.1f} dBTP, range {m1['LRA']:.1f} LU ({how})")
    return m1
