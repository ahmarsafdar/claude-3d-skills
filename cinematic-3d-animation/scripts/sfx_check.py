"""Checks sound effects and a film's mix without ears: each effect file's technical quality, the mix's balance
against the voice, and a spectrogram to look at. The user's rule: only premium sound effects, polished, never cheap
or filler. A clean file isn't premium on its own (a synthesised blip can measure clean), so every effect also goes
on the cue sheet with where it came from and its licence. This script finds the files and moments that fall short.

    python3 sfx_check.py files PATH... [--out sfx_files.json]
    python3 sfx_check.py mix --voice voice.wav[@offset] --stem sfx=sfx_stem.wav[@offset] [--stem music=music.wav ...]
                             [--mix final_mix.wav] [--plan camera_plan.json[@offset]] [--out sfx_mix.json]
                             [--spectrogram mix_spec.png]

files: every audio file given (folders are searched), with flags:
  LOW-RATE      under 44.1 kHz
  LOW-BITS      under 16 bits, or a 16/24-bit file whose samples use fewer than 12 bits (blown up from low-res)
  LOSSY         MP3, AAC, OGG or Opus under 256 kbps (at 256+ it is only a note: fine from a good library); under
                192 kbps also LOW-BITRATE
  CUTOFF        the top end stops dead (12-15 kHz carries sound, 17.5-19.5 kHz is 30+ dB under it): an MP3 at 128 kbps
                or less, a low sample rate, or a low-quality copy; dull next to a full-band recording. Measured on a
                Mixkit file: WAV and 320/192 kbps lose 7-9 dB up there, 128 kbps 89 dB, 96 kbps 85 dB
  CLIPPED       peaks flattened at full scale
  DC            a DC offset over 0.3 % (thumps at edits, wastes headroom)
  CUT-TAIL      the last 10 ms still over -40 dBFS: it ends without a fade, and clicks
  LEAD-SILENCE  more than 60 ms of silence before the sound: placed on the frame, it starts late. Most Mixkit files
                carry 70-250 ms (2-8 frames at 30 fps): trim it, or place the file that much early
  NEAR-SILENT   the loudest peak under -30 dBFS: an empty or broken file
mix: the voice against each other stem, every 100 ms (EBU R128 momentary loudness, 400 ms windows):
  MASK      while the voice speaks, a stem comes within 4 dB of it (effects) or 8 dB of it (a stem named music or
            bed), for 0.3 s or more: it covers the words. The user's rule is music about 14 dB under the voice while
            he talks, swelling in the pauses.
  DEAD-AIR  (with --mix) the mix under -60 dBFS for 0.3 s or more, in 50 ms windows: digital silence where a bed
            should run, unless the film goes silent on purpose (a blackout).
  With --mix it also measures integrated loudness (target -14 LUFS), true peak (-2 dBTP or lower before an AAC
  encode, which adds about 0.7 dB), loudness range and clipping. --spectrogram draws the mix (time across, pitch
  up): clicks show as thin vertical lines, hum as level horizontal lines, an MP3-like cut-off as a flat ceiling.
Times are film seconds (@offset = where a file starts in the film). With --plan, each flag names its shot.
Needs ffmpeg; plain python3 is enough.
"""
import json, os, re, subprocess, sys

AUDIO_EXT = (".wav", ".aif", ".aiff", ".flac", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".caf")
LOSSY = {"mp3", "aac", "vorbis", "opus"}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    r = run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
             "stream=codec_name,sample_rate,channels,bits_per_sample,bits_per_raw_sample,bit_rate:format=duration,"
             "bit_rate", "-of", "json", path])
    d = json.loads(r.stdout or "{}")
    s = (d.get("streams") or [{}])[0]
    f = d.get("format", {})
    bits = int(s.get("bits_per_raw_sample") or s.get("bits_per_sample") or 0)
    rate = s.get("bit_rate") or f.get("bit_rate")
    return dict(codec=s.get("codec_name", "?"), rate=int(s.get("sample_rate") or 0), channels=int(s.get("channels") or 0),
                bits=bits, kbps=round(int(rate) / 1000) if rate else None, dur=float(f.get("duration") or 0))


def astats(path, pre="", start=None):
    """Overall astats of the file (after the filters in pre, from start seconds) as {key: value string}."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats"] + (["-ss", f"{start:.4f}"] if start is not None else []) + \
          ["-i", path, "-af", pre + "astats=measure_perchannel=none", "-f", "null", "-"]
    out, overall = {}, False
    for line in run(cmd).stderr.splitlines():
        if "Overall" in line:
            overall = True
            continue
        if overall and "] " in line and ": " in line:
            k, _, v = line.split("] ", 1)[1].partition(": ")
            out[k.strip()] = v.strip()
    return out


def num(s, default=None):
    try:
        return float(str(s).split("/")[0])
    except (TypeError, ValueError):
        return default


def band(path, lo, hi):
    """RMS dB of the file within lo-hi Hz, through a steep FIR (biquads leak too much to see a cut-off): a 128 kbps
    MP3 of a Mixkit file lost 89 dB at 17.5-19.5 kHz against 12-15 kHz, the WAV 7 dB, 192 and 320 kbps 7-9 dB."""
    g = f"if(between(f\\,{lo}\\,{hi})\\,0\\,-150)"
    st = astats(path, f"aresample=44100,firequalizer=gain='{g}':delay=0.05:accuracy=1:wfunc=blackman,")
    return num(st.get("RMS level dB"), -200.0)


def lead_silence(path):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "silencedetect=n=-60dB:d=0.02", "-f", "null",
               "-"]).stderr
    m = re.search(r"silence_start: (-?[\d.]+)", err)
    if m and float(m.group(1)) <= 0.001:
        e = re.search(r"silence_end: ([\d.]+)", err)
        return float(e.group(1)) if e else None
    return 0.0


def check_file(path):
    p = probe(path)
    st = astats(path)
    flags = []
    if p["rate"] and p["rate"] < 44100:
        flags.append(f"LOW-RATE {p['rate']} Hz")
    eff = num(st.get("Bit depth"))
    if p["codec"].startswith("pcm") and (0 < p["bits"] < 16 or (eff is not None and 0 < eff < 12)):
        flags.append(f"LOW-BITS {p['bits']} bits, {eff:g} used" if eff is not None else f"LOW-BITS {p['bits']}")
    notes = []
    if p["codec"] in LOSSY:
        tag = f"{p['codec']} {p['kbps']} kbps" if p["kbps"] else p["codec"]
        if p["kbps"] and p["kbps"] >= 256:
            notes.append(tag)
        else:
            flags.append(f"LOSSY {tag}")
        if p["kbps"] and p["kbps"] < 192:
            flags.append(f"LOW-BITRATE {p['kbps']} kbps")
    a, b, c = (band(path, lo, hi) for lo, hi in ((12000, 15000), (16000, 17000), (17500, 19500)))
    if a > -90 and c < a - 30:
        where = "16" if b < a - 30 else "17"
        flags.append(f"CUTOFF near {where} kHz (12-15 kHz {a:.0f} dB, 17.5-19.5 kHz {c:.0f} dB)")
    peak, flat = num(st.get("Peak level dB"), -200), num(st.get("Flat factor"), 0)
    if peak >= -0.1 and flat > 0:
        flags.append(f"CLIPPED (peak {peak:.2f} dBFS, flat factor {flat:g})")
    dc = abs(num(st.get("DC offset"), 0))
    if dc > 0.003:
        flags.append(f"DC offset {dc:.4f}")
    if p["dur"] > 0.03:
        tail = num(astats(path, start=max(0.0, p["dur"] - 0.01)).get("Peak level dB"), -200)
        if tail > -40:
            flags.append(f"CUT-TAIL (last 10 ms peak {tail:.0f} dBFS)")
    lead = lead_silence(path)
    if lead is None:
        flags.append("NEAR-SILENT (silent throughout)")
    elif lead > 0.06:
        flags.append(f"LEAD-SILENCE {lead * 1000:.0f} ms")
    if peak < -30 and lead is not None:
        flags.append(f"NEAR-SILENT (peak {peak:.0f} dBFS)")
    return dict(file=path, codec=p["codec"], rate=p["rate"], bits=p["bits"], kbps=p["kbps"], channels=p["channels"],
                seconds=round(p["dur"], 3), peak_db=round(peak, 1), rms_db=round(num(st.get("RMS level dB"), -200), 1),
                flags=flags, notes=notes)


def series(path, offset, kind):
    """Film time -> value, every 100 ms (kind M: momentary loudness) or 50 ms (kind RMS: dBFS)."""
    if kind == "M":
        af = "aresample=48000,asetnsamples=n=4800:p=0,ebur128=metadata=1,ametadata=mode=print:key=lavfi.r128.M:file=-"
        key, step = "lavfi.r128.M=", 0.1
    else:
        af = ("aresample=48000,asetnsamples=n=2400:p=0,astats=metadata=1:reset=1:measure_perchannel=none:"
              "measure_overall=RMS_level,ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-")
        key, step = "lavfi.astats.Overall.RMS_level=", 0.05
    out = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", af, "-f", "null", "-"]).stdout
    vals = []
    for line in out.splitlines():
        if line.startswith(key):
            v = line[len(key):].strip()
            vals.append(-200.0 if v in ("-inf", "nan", "") else max(-200.0, float(v)))
    return [(round(offset + k * step, 2), v) for k, v in enumerate(vals)], step


def at(seq, step, t):
    k = int(round((t - seq[0][0]) / step)) if seq else -1
    return seq[k][1] if 0 <= k < len(seq) else -200.0


def runs(times, step, min_len):
    """[(start, end)] of runs of consecutive times at least min_len long."""
    out, cur = [], None
    for t in times:
        if cur and t - cur[1] <= step * 1.5:
            cur[1] = t
        else:
            if cur:
                out.append(tuple(cur))
            cur = [t, t]
    if cur:
        out.append(tuple(cur))
    return [(a, b + step) for a, b in out if b + step - a >= min_len - 1e-6]


def summary(path):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    tail = err[err.rfind("Summary:"):] if "Summary:" in err else err
    g = lambda rx: (lambda m: float(m.group(1)) if m else None)(re.search(rx, tail))
    return dict(lufs=g(r"I:\s+(-?[\d.]+) LUFS"), lra=g(r"LRA:\s+(-?[\d.]+) LU"), true_peak=g(r"Peak:\s+(-?[\d.]+) dBFS"))


def split_at(s):
    p, _, off = s.rpartition("@") if re.search(r"@-?[\d.]+$", s) else (s, "", "0")
    return p, float(off or 0)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("files", "mix"):
        sys.exit(__doc__)
    mode, argv = sys.argv[1], sys.argv[2:]
    opts, stems, plans, pos = {}, [], [], []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--"):
            k, v = a[2:], argv[i + 1]
            i += 2
            if k == "stem":
                name, _, path = v.partition("=")
                stems.append((name, *split_at(path)))
            elif k == "plan":
                plans.append(split_at(v))
            else:
                opts[k] = v
            continue
        pos.append(a)
        i += 1

    if mode == "files":
        paths = []
        for p in pos:
            if os.path.isdir(p):
                paths += sorted(os.path.join(dp, n) for dp, _, fs in os.walk(p) for n in fs
                                if n.lower().endswith(AUDIO_EXT))
            else:
                paths.append(p)
        if not paths:
            sys.exit("no audio files given")
        rows = [check_file(p) for p in paths]
        bad = [r for r in rows if r["flags"]]
        for r in rows:
            print(f"{'!!' if r['flags'] else '  '} {os.path.basename(r['file'])[:40]:40s} {r['codec']:9s} "
                  f"{r['rate'] / 1000:g} kHz {r['bits'] or '-'} bit {r['seconds']:6.2f}s peak {r['peak_db']:6.1f}"
                  + ("  " + " | ".join(r["flags"]) if r["flags"] else "")
                  + (f"  ({', '.join(r['notes'])})" if r["notes"] else ""))
        print(f"sfx files: {len(rows)}, flagged {len(bad)}")
        if "out" in opts:
            json.dump(rows, open(opts["out"], "w"), indent=1)
            print("wrote", opts["out"])
        return

    # ---- mix
    if "voice" not in opts or not stems:
        sys.exit("mix needs --voice and at least one --stem name=path")
    shots = []
    for p, off in plans:
        for d in json.load(open(p)):
            shots.append((d["t0"] + off, d.get("name", d.get("id"))))
    shots.sort()
    shot_at = lambda t: next((n for t0, n in reversed(shots) if t0 <= t + 1e-6), "") if shots else ""
    vpath, voff = split_at(opts["voice"])
    voice, step = series(vpath, voff, "M")
    active = sorted(v for _, v in voice if v > -50)
    vmed = active[len(active) // 2] if active else -30
    speech = [(t, v) for t, v in voice if v >= vmed - 10]
    report = dict(voice=dict(file=vpath, median_lufs=round(vmed, 1), speech_s=round(len(speech) * step, 1)),
                  stems={}, flags=[])
    print(f"voice: median {vmed:.1f} LUFS while speaking ({len(speech) * step:.0f} s of speech)")
    for name, path, off in stems:
        seq, _ = series(path, off, "M")
        limit = -8 if re.search(r"music|bed|amb", name, re.I) else -4
        diffs = [(t, at(seq, step, t) - v) for t, v in speech]
        under = sorted(d for _, d in diffs)
        med_under = under[len(under) // 2] if under else 0
        bad = runs([t for t, d in diffs if d >= limit], step, 0.3)
        report["stems"][name] = dict(file=path, median_vs_voice_db=round(med_under, 1), limit_db=limit)
        print(f"{name}: {med_under:+.1f} dB against the voice while he speaks (median); MASK over {limit:+d} dB: "
              f"{len(bad)}")
        for a, b in bad:
            worst = max(d for t, d in diffs if a - 1e-6 <= t < b)
            row = dict(kind="MASK", stem=name, start=round(a, 2), end=round(b, 2), worst_db=round(worst, 1),
                       shot=shot_at(a))
            report["flags"].append(row)
            print(f"   MASK {name} {a:7.2f}-{b:7.2f}s  {worst:+.1f} dB against the voice" +
                  (f"  ({row['shot']})" if row["shot"] else ""))
    if "mix" in opts:
        mpath, moff = split_at(opts["mix"])
        s = summary(mpath)
        st = astats(mpath)
        clipped = num(st.get("Peak level dB"), -200) >= -0.1 and num(st.get("Flat factor"), 0) > 0
        report["mix"] = dict(file=mpath, **s, clipped=clipped)
        tp = s["true_peak"]
        notes = []
        if s["lufs"] is not None and abs(s["lufs"] + 14) > 0.5:
            notes.append(f"loudness {s['lufs']:.1f} LUFS, not -14")
        if tp is not None and tp > -2.0:
            notes.append(f"true peak {tp:.1f} dBTP: over -2 before an AAC encode")
        if clipped:
            notes.append("clipped")
        print(f"mix: {s['lufs']} LUFS, true peak {tp} dBTP, LRA {s['lra']} LU" +
              ("  !! " + "; ".join(notes) if notes else "  ok"))
        rms, rstep = series(mpath, moff, "RMS")
        for a, b in runs([t for t, v in rms if v < -60], rstep, 0.3):
            row = dict(kind="DEAD-AIR", start=round(a, 2), end=round(b, 2), shot=shot_at(a))
            report["flags"].append(row)
            print(f"   DEAD-AIR {a:7.2f}-{b:7.2f}s" + (f"  ({row['shot']})" if row["shot"] else ""))
        if "spectrogram" in opts:
            run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", mpath, "-lavfi",
                 "showspectrumpic=s=1800x600:legend=1:scale=log", "-frames:v", "1", opts["spectrogram"]])
            print("spectrogram:", opts["spectrogram"])
    print(f"mix flags: {len(report['flags'])}")
    if "out" in opts:
        json.dump(report, open(opts["out"], "w"), indent=1)
        print("wrote", opts["out"])


main()
