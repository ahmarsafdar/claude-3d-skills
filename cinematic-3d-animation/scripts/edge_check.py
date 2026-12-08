"""Checks that the edges in rendered frames are smooth: anti-aliased, not jagged or stair-stepped, at full size.
Run it on test frames before the full render (fix_frames.py center: renders of the key shots, with the final
settings) and on the real frames after it.

    python3 edge_check.py FRAMES [--plan camera_plan.json[@offset] ...] [--cuts 1,101,...] [--fps 30] [--first N]
                          [--frames 435,1307,...] [--out edge_check.json] [--sheet edge_sheet.jpg] [--limit 0.12]

FRAMES    a folder of numbered frames (f_0001.png), a pattern (renders/f_####.png), or a finished video, as for
          frame_check.py. Frame numbers are scene frames (the lowest on disk is the first unless --first says
          otherwise). fix_frames.py names its renders f_0435_center.png: use the pattern renders/fix/f_####_center.png
--frames  the frames to check; else every shot's middle frame (from --plan or --cuts, like frame_check.py); else 12
          frames spread over the film
--limit   the share of hard edges over which a frame is JAGGED (default 0.12)
--out     the numbers as JSON; --sheet  the worst 64 px patch of each frame, 4x enlarged with no smoothing, in order

How: each frame, at full size in grey. Every strong edge (a step of 24+ levels between two neighbouring pixels, the
biggest step of a 4-pixel run that changes 48+ levels one way) is measured, across rows and down columns, by how much
of its change happens between that one pair of pixels. A rendered edge with anti-aliasing spreads its change over two
or three pixels; a jagged edge makes it in one (90 % or more of it: "hard"). The frame's score is the share of its
strong edges that are hard.
Measured on Blender 5.2 EEVEE at 1080x1920: every shot of the finished deep-sea film (32 samples, the default 1.5 px
filter) scored 0-4.7 % (most under 1 %); the skill's test scene 0 % at 8, 16 and 32 samples, 41-71 % at 1 sample (no
anti-aliasing) and 16-64 % with a 0.01 px filter. Straight edges lined up with the pixel grid (a frame border, a
title card) count as hard in any render, so a frame of mostly such edges can score high without being jagged: look
at its patch on the sheet before acting on a JAGGED. Fewer than 200 strong edges (fog, a blur, a blackout) is "few
edges", not scored. About 0.3 s a frame; plain python3 and ffmpeg.

A JAGGED frame comes from the render settings: samples (EEVEE taa_render_samples under 32), a filter under 1 px
(render.filter_size, Cycles filter_width), a resolution percentage under 100, frames saved as JPEG; or from thin,
bright, high-contrast detail (wires, stars, hair). render_guard.py --check reads the settings. Fix, re-render the
frames, and check again.
"""
import json, os, re, subprocess, sys, tempfile
from operator import sub

VIDEO_EXT = (".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi")
IMAGE_RE = re.compile(r"^(.*?)(\d+)\.(png|jpe?g|exr|tiff?|bmp)$", re.I)
CELL = 64


def parse_args(argv):
    opts, plans, pos = {}, [], []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--"):
            k, v = a[2:], argv[i + 1]
            i += 2
            if k == "plan":
                p, _, off = v.partition("@")
                plans.append((p, float(off or 0)))
            else:
                opts[k] = v
            continue
        pos.append(a)
        i += 1
    if len(pos) != 1:
        sys.exit(__doc__)
    return pos[0], opts, plans


def frame_source(src):
    """(printf pattern, sorted frame numbers on disk) for a folder or a pattern."""
    if os.path.isdir(src):
        groups = {}
        for n in os.listdir(src):
            m = IMAGE_RE.match(n)
            if m:
                groups.setdefault((m.group(1), m.group(3), len(m.group(2))), []).append(int(m.group(2)))
        if not groups:
            sys.exit(f"no numbered frames in {src}")
        (pre, ext, width), nums = max(groups.items(), key=lambda kv: len(kv[1]))
        return os.path.join(src, f"{pre}%0{width}d.{ext}"), sorted(set(nums))
    pat = re.sub(r"#+", lambda m: f"%0{len(m.group(0))}d", src)
    d, base = os.path.split(pat)
    m = re.search(r"%0?(\d*)d", base)
    if not m:
        sys.exit(f"{src}: not a folder, a frame pattern (%04d or ####) or a video")
    rx = re.compile("^" + re.escape(base[:m.start()]) + r"(\d+)" + re.escape(base[m.end():]) + "$")
    nums = sorted(int(mm.group(1)) for mm in map(rx.match, os.listdir(d or ".")) if mm)
    return pat, nums


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate", "-of", "json", path],
                       capture_output=True, text=True, check=True)
    s = json.loads(r.stdout)["streams"][0]
    num, den = (float(x) for x in s["r_frame_rate"].split("/"))
    return int(s["width"]), int(s["height"]), (num / den if den else 0.0)


def measure(buf, W, H):
    """(strong edges, hard edges, {cell: [hard, edges]}) for one grey frame."""
    rows = [buf[y * W:(y + 1) * W] for y in range(H)]
    total = hard = 0
    cells = {}

    def count(v0, v1, v2, v3, x, y):
        nonlocal total, hard
        d = v2 - v1
        a, b = v1 - v0, v3 - v2
        if d > 0:
            if a < 0 or b < 0 or a > d or b > d:
                return
            t = v3 - v0
        else:
            if a > 0 or b > 0 or a < d or b < d:
                return
            t, d = v0 - v3, -d
        if t < 48:
            return
        c = cells.setdefault((x // CELL, y // CELL), [0, 0])
        c[1] += 1
        total += 1
        if d >= 0.9 * t:
            c[0] += 1
            hard += 1

    for y in range(H):                                       # across each row
        r = rows[y]
        for x in [i for i, dv in enumerate(map(sub, r[1:], r[:-1])) if dv >= 24 or dv <= -24]:
            if 1 <= x <= W - 3:
                count(r[x - 1], r[x], r[x + 1], r[x + 2], x, y)
    for y in range(1, H - 2):                                # down each column, between rows y and y+1
        r0, r1, r2, r3 = rows[y - 1], rows[y], rows[y + 1], rows[y + 2]
        for x in [i for i, dv in enumerate(map(sub, r2, r1)) if dv >= 24 or dv <= -24]:
            count(r0[x], r1[x], r2[x], r3[x], x, y)
    return total, hard, cells


def main():
    src, opts, plans = parse_args(sys.argv[1:])
    video = os.path.isfile(src) and src.lower().endswith(VIDEO_EXT)
    fps = float(opts.get("fps", 30))
    LIMIT = float(opts.get("limit", 0.12))

    shots_t, plan_end = [], None
    for p, off in plans:
        for d in json.load(open(p)):
            shots_t.append((d["t0"] + off, d.get("name", d.get("id"))))
            if "t1" in d:
                plan_end = max(plan_end or 0.0, d["t1"] + off)
    if video:
        W, H, fps = probe(src)
        pattern, on_disk, first = None, None, 1
        n_frames = int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0",
                                       "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", src],
                                      capture_output=True, text=True, check=True).stdout.strip() or 0)
        last = first + n_frames - 1
    else:
        pattern, on_disk = frame_source(src)
        if not on_disk:
            sys.exit(f"no frames match {src}")
        W, H, _ = probe(pattern % on_disk[0])
        first = int(opts.get("first", on_disk[0]))
        last = on_disk[-1]
    if plan_end is not None:
        last = min(last, first + int(round(plan_end * fps)) - 1)

    # ---- which frames: given, else each shot's middle, else 12 spread over the film
    if "frames" in opts:
        picks = [(int(f), f"@{int(f)}") for f in opts["frames"].split(",") if f]
    else:
        starts = sorted((first + int(round(t * fps)), n) for t, n in shots_t)
        if "cuts" in opts:
            starts = sorted((int(f), f"@{int(f)}") for f in opts["cuts"].split(",") if f)
        if starts:
            ends = [f - 1 for f, _ in starts[1:]] + [last]
            picks = [((a + b) // 2, n) for (a, n), b in zip(starts, ends) if b >= a]
        else:
            picks = [(first + round(k * (last - first) / 11), f"@{first + round(k * (last - first) / 11)}")
                     for k in range(12)]
    if not video:
        have = set(on_disk)
        gone = [f for f, _ in picks if f not in have]
        if gone:
            print("not on disk, skipped:", gone[:20])
        picks = [(f, n) for f, n in picks if f in have]
    if not picks:
        sys.exit("no frames to check")

    # ---- full-size grey frames
    P = W * H
    if video:
        sel = "+".join(f"eq(n\\,{f - first})" for f, _ in picks)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"select={sel},format=gray", "-fps_mode",
                              "passthrough", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        bufs = [raw[i * P:(i + 1) * P] for i in range(len(raw) // P)]
    else:
        bufs = [subprocess.run(["ffmpeg", "-v", "error", "-i", pattern % f, "-vf", "format=gray", "-f", "rawvideo",
                                "-"], capture_output=True, check=True).stdout for f, _ in picks]

    results = []
    print(f"{len(picks)} frames, {W}x{H}, hard edge share over {LIMIT:g} = JAGGED")
    for (f, name), buf in zip(picks, bufs):
        if len(buf) != P:
            print(f"  frame {f}: couldn't decode")
            continue
        total, hard, cells = measure(buf, W, H)
        share = hard / total if total else 0.0
        worst = max(cells.items(), key=lambda kv: (kv[1][0], kv[1][1]))[0] if cells else (0, 0)
        cx, cy = min(worst[0] * CELL, W - CELL), min(worst[1] * CELL, H - CELL)
        verdict = "JAGGED" if total >= 200 and share > LIMIT else ("few edges" if total < 200 else "ok")
        results.append(dict(frame=f, shot=name, edges=total, hard=hard, share=round(share, 3), verdict=verdict,
                            patch=[cx, cy]))
        print(f"  {name:8s} frame {f:5d}: {total:7d} strong edges, {share:6.1%} hard  {verdict}"
              + (f"  (worst patch at x {cx}, y {cy})" if verdict == "JAGGED" else ""))
    jagged = [r for r in results if r["verdict"] == "JAGGED"]
    print(f"jagged: {len(jagged)} of {len(results)}" + (": " + ", ".join(f"{r['shot']} {r['frame']}" for r in jagged)
                                                        if jagged else ""))
    if "out" in opts:
        json.dump(dict(source=os.path.abspath(src), limit=LIMIT, frames=results), open(opts["out"], "w"), indent=1)
        print("wrote", opts["out"])

    # ---- the sheet: each frame's worst patch, 4x with no smoothing
    if "sheet" in opts and results:
        with tempfile.TemporaryDirectory() as tmp:
            for k, r in enumerate(results):
                crop = f"crop={CELL}:{CELL}:{r['patch'][0]}:{r['patch'][1]},scale={CELL * 4}:{CELL * 4}:flags=neighbor"
                inp = ["-ss", f"{(r['frame'] - first) / fps:.4f}", "-i", src] if video else ["-i", pattern % r["frame"]]
                subprocess.run(["ffmpeg", "-v", "error", "-y", *inp, "-vf", crop, "-frames:v", "1",
                                os.path.join(tmp, f"p_{k:04d}.png")], check=True)
            cols = min(8, len(results))
            rows = -(-len(results) // cols)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", os.path.join(tmp, "p_%04d.png"),
                            "-vf", f"tile={cols}x{rows}:padding=4:color=white", "-frames:v", "1", "-q:v", "2",
                            opts["sheet"]], check=True)
        print(f"sheet: {opts['sheet']} ({cols} across, in order: " +
              ", ".join(f"{k + 1}={r['shot']}" for k, r in enumerate(results)) + ")")


main()
