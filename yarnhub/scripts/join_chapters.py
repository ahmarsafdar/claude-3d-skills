#!/usr/bin/env python3
"""A film from its chapters (yarnhub skill; plain python3 and ffmpeg).

A full film is built a chapter at a time: each chapter is its own project (kind sequence), approved, rendered and
delivered on its own. This joins the delivered chapters, in the order given, into one file.

    python3 -I $YH/scripts/join_chapters.py OUT.mp4 CHAPTER_PROJECT CHAPTER_PROJECT [...] [--lufs -12] [--true-peak -2]

- The picture is each chapter's delivered file (film.json "out"), copied, not encoded again: hard cuts between
  chapters, as in the reference films.
- The sound is each chapter's audio/mix.wav, joined sample for sample and encoded once (AAC 320 kbit/s), so there
  is no gap or click at a join.
- Every chapter must have the same size and frame rate, a delivered file with as many frames as its film.json says,
  and a mix of its own length.
It prints each chapter's start time (the YouTube chapter list), then checks the joined file: frames, length,
loudness, true peak, and that nothing falls silent. Exit 2 when something is to fix. Then measure it as a film:
    python3 -I $YH/scripts/style_check.py OUT.mp4 --kind film --pace <land|jets|ships>
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
             "stream=width,height,r_frame_rate,nb_read_packets,codec_name,pix_fmt", "-of", "json", path])
    if r.returncode != 0:
        sys.exit(f"cannot read {path}: {r.stderr.strip()[:200]}")
    s = json.loads(r.stdout)["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return dict(w=int(s["width"]), h=int(s["height"]), fps=float(num) / float(den), frames=int(s["nb_read_packets"]),
                codec=s["codec_name"], pix=s["pix_fmt"])


def wav_seconds(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None


def mmss(t):
    t = int(t + 1e-6)                                   # never later than the chapter's first frame
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("chapters", nargs="+")
    ap.add_argument("--lufs", type=float, default=-12.0)
    ap.add_argument("--true-peak", type=float, default=-2.0)
    a = ap.parse_args()
    if len(a.chapters) < 2:
        sys.exit("join_chapters.py: give two or more chapter projects, in film order")
    rows, problems = [], []
    for c in a.chapters:
        root = os.path.abspath(os.path.expanduser(c))
        try:
            film = json.load(open(os.path.join(root, "film.json")))
        except (OSError, ValueError):
            sys.exit(f"{c}: no film.json: not a chapter project")
        video, mix = os.path.join(root, film["out"]), os.path.join(root, "audio", "mix.wav")
        for p, what in ((video, "delivered file (finish.py encode)"), (mix, "mix (mix.py)")):
            if not os.path.exists(p):
                sys.exit(f"{c}: no {what} at {os.path.relpath(p, root)}")
        v = probe(video)
        n, fps = int(film["frames"]), float(film["fps"])
        if v["frames"] != n:
            problems.append(f"{film['name']}: its file has {v['frames']} frames and its film.json {n}: encode it again")
        ws = wav_seconds(mix)
        if ws is None or abs(ws - n / fps) > 0.5 / fps:
            problems.append(f"{film['name']}: its mix runs {ws} s and the chapter {n / fps:.3f} s: mix it again")
        rows.append(dict(root=root, name=film["name"], title=film.get("title", film["name"]), video=video, mix=mix,
                         frames=n, fps=fps, **{k: v[k] for k in ("w", "h", "codec", "pix")}))
    first = rows[0]
    for r in rows[1:]:
        if (r["w"], r["h"]) != (first["w"], first["h"]) or abs(r["fps"] - first["fps"]) > 1e-6:
            problems.append(f"{r['name']} is {r['w']}x{r['h']} at {r['fps']:g} fps and {first['name']} "
                            f"{first['w']}x{first['h']} at {first['fps']:g}: chapters of one film share size and rate")
        if (r["codec"], r["pix"]) != (first["codec"], first["pix"]):
            problems.append(f"{r['name']} is {r['codec']} {r['pix']} and {first['name']} {first['codec']} "
                            f"{first['pix']}: encode both with finish.py encode")
    if problems:
        for p in problems:
            print("FIX: " + p)
        sys.exit(2)
    out = os.path.abspath(os.path.expanduser(a.out))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fps, total = first["fps"], sum(r["frames"] for r in rows)
    print(f"{len(rows)} chapters, {total} frames at {fps:g} fps ({total / fps:.2f} s), {first['w']}x{first['h']}")
    t = 0.0
    for r in rows:
        print(f"  {mmss(t):>7}  {r['title']}  ({r['frames'] / fps:.1f} s, {r['name']})")
        t += r["frames"] / fps
    with tempfile.TemporaryDirectory() as tmp:
        vlist, wav = os.path.join(tmp, "v.txt"), os.path.join(tmp, "mix.wav")
        with open(vlist, "w") as f:
            f.writelines("file '" + r["video"].replace("'", "'\\''") + "'\n" for r in rows)
        cmd = ["ffmpeg", "-v", "error", "-y"]
        for r in rows:
            cmd += ["-i", r["mix"]]
        cmd += ["-filter_complex", "".join(f"[{i}:a]" for i in range(len(rows))) + f"concat=n={len(rows)}:v=0:a=1[a]",
                "-map", "[a]", "-c:a", "pcm_s24le", "-ar", "48000", wav]
        r1 = run(cmd)
        if r1.returncode != 0:
            sys.exit("joining the mixes failed: " + r1.stderr.strip()[-300:])
        r2 = run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", vlist, "-i", wav, "-map", "0:v:0",
                  "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags",
                  "+faststart", out])
        if r2.returncode != 0:
            sys.exit("joining the chapters failed: " + r2.stderr.strip()[-300:])
    # ---- the joined file, checked
    v = probe(out)
    fixes = []
    if v["frames"] != total:
        fixes.append(f"{v['frames']} frames in the joined file, {total} in its chapters")
    m = run(["ffmpeg", "-nostats", "-i", out, "-map", "0:a:0", "-af",
             "ebur128=peak=true,silencedetect=noise=-40dB:d=0.5", "-f", "null", "-"]).stderr
    tail = m[m.rfind("Summary:"):]
    lufs = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    peak = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    quiet = re.findall(r"silence_start: (-?[\d.]+)", m)
    lufs, peak = (float(lufs.group(1)) if lufs else None), (float(peak.group(1)) if peak else None)
    if lufs is None or abs(lufs - a.lufs) > 0.8:
        fixes.append(f"loudness {lufs} LUFS, not {a.lufs:g}: the chapters were mastered to different targets")
    if peak is None or peak > a.true_peak + 0.3:
        fixes.append(f"true peak {peak} dBTP, over {a.true_peak:g}")
    if quiet:
        fixes.append("nothing sounds for half a second at " + ", ".join(f"{float(q):.1f} s" for q in quiet[:6])
                     + ": a chapter ends or starts in silence (its air bed should run to its last frame)")
    print(f"wrote {out}: {v['frames']} frames, {v['frames'] / fps:.2f} s, {lufs} LUFS, true peak {peak} dBTP, "
          f"{len(quiet)} silence(s)")
    for f in fixes:
        print("FIX: " + f)
    if fixes:
        sys.exit(2)
    print("next: style_check.py on it with --kind film, and the chapter list above goes in the description.")


if __name__ == "__main__":
    main()
