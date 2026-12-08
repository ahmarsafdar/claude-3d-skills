"""Before/after contact sheet: one frame from the middle of every shot, original next to new.

    python3 compare_sheet.py <before.mp4> <after.mp4> <out.jpg> [--plan camera_plan.json[@offset] ...]
                             [--every SECONDS] [--cols N]

With camera plan JSONs (written by camrig.build; @offset = where that scene starts in the film, in seconds) the
sheet takes each shot's middle frame; without, a frame every --every seconds (default 3). Portrait pairs sit side
by side (original left), landscape pairs stack (original on top). Needs ffmpeg.
"""
import json, os, subprocess, sys, tempfile

argv = sys.argv[1:]
before, after, out = argv[:3]
opts, plans = {}, []
i = 3
while i < len(argv):
    k, v = argv[i][2:], argv[i + 1]
    i += 2
    if k == "plan":
        p, _, off = v.partition("@")
        plans.append((p, float(off or 0)))
    else:
        opts[k] = v


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate:format=duration", "-of", "json", path],
                       capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    s = d["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return int(s["width"]), int(s["height"]), float(num) / float(den), float(d["format"]["duration"])


w, h, fps, dur = probe(after)
portrait = w < h
times = []
if plans:
    for p, off in plans:
        for d in json.load(open(p)):
            f0 = round(d["t0"] * fps)
            f1 = max(f0, round(d["t1"] * fps) - 1)
            times.append(round((f0 + f1) / 2) / fps + off)
else:
    step = float(opts.get("every", 3))
    t = step / 2
    while t < dur:
        times.append(t)
        t += step
times = [t for t in sorted(times) if t < dur]
tw, th = (216, 384) if portrait else (384, 216)
tmp = tempfile.mkdtemp()
for n, t in enumerate(times):
    for k, src in enumerate((before, after)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1",
                        "-vf", f"scale={tw}:{th}", os.path.join(tmp, f"f{n:03d}_{k}.png")], check=True)
    pad = f"[0]pad={tw + 4}:{th}:0:0:0x161616[a];[a][1]hstack=inputs=2" if portrait else \
          f"[0]pad={tw}:{th + 4}:0:0:0x161616[a];[a][1]vstack=inputs=2"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(tmp, f"f{n:03d}_0.png"),
                    "-i", os.path.join(tmp, f"f{n:03d}_1.png"), "-filter_complex", pad,
                    os.path.join(tmp, f"{n:03d}.png")], check=True)
cols = max(1, min(int(opts.get("cols", 6 if portrait else 4)), len(times)))
rows = (len(times) + cols - 1) // cols
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(tmp, "%03d.png"),
                "-vf", f"tile={cols}x{rows}:padding=18:margin=12:color=0x101010", "-q:v", "3", out], check=True)
print("wrote", out, len(times), "pairs")
