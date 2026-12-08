"""Checks a film's real rendered frames before the finish: every frame present and whole, black runs, one-frame
flashes, pops on a shot's first or last frame, and whether the motion inside each shot is smooth (pops, freezes,
flicker), plus a sheet of every shot's middle frame. The checks before the render (stills, check_cameras.py,
motion_check.py) run without motion blur, so they can't see what the real frames show: on the deep-sea film 9 of 67
first frames came out as motion-blur smears, found only here.

    python3 frame_check.py FRAMES [--plan camera_plan.json[@offset] ...] [--cuts 1,101,...] [--fps 30]
                           [--first N] [--last N] [--out frame_check.json] [--sheet frame_sheet.jpg]
                           [--flags flags.jpg]

FRAMES    a folder of numbered frames (f_0001.png, as Blender writes f_####), a pattern (renders/f_%04d.png or
          renders/f_####.png), or a finished video (.mp4/.mov/.mkv: no missing-frame check; its frames are read in
          order, and the plan's times go by --fps when given, else by the file's own rate).
          Numbers are scene frames: the lowest on disk is the scene's first frame unless --first says otherwise;
          --last defaults to the plan's end, else the highest on disk.
--plan    camrig's camera_plan.json, one per scene (@offset = where that scene starts in the film, in seconds): the
          shot names, cut frames (first + round(t0 x fps), as camrig keys them), whip-ins and handheld shots
--cuts    or the shots' first frames as frame numbers, when there is no plan (without either, no pop checks)
--fps     for the plan's times (default 30). A plan that ends away from the last frame means a wrong --fps. On a
          video, --fps still governs the plan's times when it is given (without it, the file's rate): a plan in
          frames / 30 (zack-d's frame_plan.json) needs --fps 30 on its 29.97 video too, or its cut list slides about
          5 frames by 3 minutes (the file's rate was always used before 2026-11-27).
--black 4 / --min-step 2 / --min-p98 12 / --ratio 3 / --flicker 0.6   the thresholds below
--out     the results as JSON (frames, cuts, black, flash, first_pop, last_pop, pop, fast, freeze, flicker,
          luma_by_shot)
--sheet   every shot's middle frame tiled in film order (12 across for portrait), to look at
--flags   every flag's frames, before, at and after (for a run: its first, middle and last), 4 flags a row, in film
          order (the first 48), so each one can be looked at

Checks, on 54x96 grey thumbnails (long side 96 px; a step is the mean absolute difference between two frames, 0-255):
  missing, truncated  frames not on disk, or PNG/JPEG files cut short by an interrupted render. The check stops
                      there (exit status 1): render those first.
  black      runs of frames with mean luma under --black
  flash      a frame inside a shot that differs from both neighbours (both steps over --min-step) while they agree
             with each other (the steps --ratio times the skip across it + 0.5): a light or prop keyed for one frame
  first_pop  a shot's first step (frame 1 to 2) much bigger than its second: the mean over --min-step and --ratio
             times the second's + 0.5, or the 98th-percentile pixel change over --min-p98 and --ratio times the
             second's + 2. The p98 catches a small object's smear that the frame-wide mean dilutes (the deep-sea
             film's E01 smear: mean ratio 1.9, p98 ratio 3.6). The first frame caught something mid-jump: with motion
             blur, the shutter sampled a jump across the cut (a centred shutter samples before the cut); without
             blur, a key landing a frame late.
  last_pop   the same at a shot's end: the shutter sampling a jump toward the next shot (one keyed LINEAR or BEZIER,
             which a centred shutter partly sees and a START shutter sees more of: the deep-sea W01's last frame,
             where the hero's spine pose was keyed BEZIER into the cut, missed by a mean-only rule), a key landing a
             frame early, or a camera holding still through the last frame's shutter (camrig keys only the shot's
             own frames)
Smooth motion inside a shot (steps between a shot's own frames, away from its cuts; pop and fast need the cut list):
  pop        one step much bigger (mean or p98, --ratio times) than the steps around it (their median over 5 frames
             each side) and than the steps just before and after it: something jumped in one frame between calm
             frames. A pose or prop keyed a frame off, an IK flip, a constraint snapping, a light switched. Also per
             block (the thumbnail cut 6 x 8): one block's step 4 times its own median and its neighbours' (+1), and 8
             levels or more, with "where" its centre as fractions of the frame. A moving camera hides a limb's jump
             in the frame-wide numbers (a 40 px jump of a 400 px patch: 2.1x the p98 around it) but not in its own
             block (6.9x). Small jumps (a whole frame 8 px) are under what 96 px thumbnails can see: motion_check.py
             finds those before the render.
  fast       a run of such big steps: usually fast action (a dive out of frame, a sub dropping into place, a whip),
             sometimes a jump keyed over two frames. One event per run.
             On the finished deep-sea film: 12 pops (4 frame-wide, its lights failing before the blackout; 8 in a
             block: drifting specks, a whip, a handheld shot, a fist swinging) and 17 fast runs, all deliberate or
             natural. A planted 40 px jump of a 400 px patch, a duplicated frame and a 2-frame hold were all found.
  freeze     the picture stops dead for 1-2 frames while the shot around it moves (median step 0.8 or more): a
             duplicated frame or a hold in the keys. The motion stutters.
  flicker    the frame's brightness see-saws, up-down-up-down, by --flicker levels or more on 4 or more steps in a
             row: a light or shadow flickering, noise, a strobe. The deep-sea film's 6 were a warning light and the
             old-film flicker on an archive photo (both deliberate).
Whip-ins, whip-outs and handheld shots move hard on purpose: their flags are marked, still listed. Every flag gets
looked at in the frames, never auto-fixed. Re-render bad frames alone with fix_frames.py (start: for a smeared
first frame, end: for a smeared last frame), keep the originals, swap the fixes in and run this again. For a pop,
freeze or flicker, find the key behind it first (fix_frames.py diag:), fix it in the scene, then re-render the frames
it touched. Deliberate flags (a blackout, lights striking, fast action) go in the report. Needs ffmpeg; plain python3
is enough.
"""
import json, math, os, re, subprocess, sys, tempfile
from operator import sub

VIDEO_EXT = (".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi")
IMAGE_RE = re.compile(r"^(.*?)(\d+)\.(png|jpe?g|exr|tiff?|bmp)$", re.I)
# ffmpeg (9.0.1) refuses a select= of more than 100 eq() terms: "Cannot allocate memory", exit 244. It counts terms, not
# digits, and ( ) groups don't help. A flags sheet takes 3 frames a flag, so about 34 flags reach it: video_stills()
# pulls the frames SELECT_CHUNK terms to a call, and a video's shots sheet stays one call up to SELECT_LIMIT shots.
SELECT_LIMIT = 100
SELECT_CHUNK = 20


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


def whole(path):
    """False for a frame cut short (an interrupted render leaves PNGs without their IEND chunk)."""
    try:
        size = os.path.getsize(path)
        if size == 0:
            return False
        low = path.lower()
        tail = {".png": b"IEND\xaeB`\x82", ".jpg": b"\xff\xd9", ".jpeg": b"\xff\xd9"}.get(os.path.splitext(low)[1])
        if tail is None:
            return True
        with open(path, "rb") as fh:
            fh.seek(-len(tail), os.SEEK_END)
            return fh.read(len(tail)) == tail
    except OSError:
        return False


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate", "-of", "json", path],
                       capture_output=True, text=True, check=True)
    s = json.loads(r.stdout)["streams"][0]
    num, den = (float(x) for x in s["r_frame_rate"].split("/"))
    return int(s["width"]), int(s["height"]), (num / den if den else 0.0)


def video_stills(src, wanted, tmp):
    """Full-size PNG stills of a video's frames. `wanted` are 0-based frame indexes in decode order, the numbering of
    the thumbnail pass. They are written to tmp as s_00001.png, s_00002.png ... in index order, one ffmpeg call per
    SELECT_CHUNK frames (each call stops after its last frame). Returns {index: path}."""
    uniq = sorted(set(wanted))
    for c in range(0, len(uniq), SELECT_CHUNK):
        part = uniq[c:c + SELECT_CHUNK]
        sel = "+".join(f"eq(n\\,{i})" for i in part)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", f"select={sel}", "-fps_mode", "passthrough",
                        "-frames:v", str(len(part)), "-start_number", str(c + 1), os.path.join(tmp, "s_%05d.png")],
                       check=True)
    place = {i: os.path.join(tmp, f"s_{k + 1:05d}.png") for k, i in enumerate(uniq)}
    gone = [i for i, p in place.items() if not os.path.isfile(p)]
    if gone:
        sys.exit(f"ffmpeg wrote no still for frames {gone[:10]} of {src}")
    return place


def main():
    src, opts, plans = parse_args(sys.argv[1:])
    video = os.path.isfile(src) and src.lower().endswith(VIDEO_EXT)
    fps = float(opts.get("fps", 30))
    BLACK, MIN_STEP, RATIO = float(opts.get("black", 4)), float(opts.get("min-step", 2)), float(opts.get("ratio", 3))
    MIN_P98, FLICKER = float(opts.get("min-p98", 12)), float(opts.get("flicker", 0.6))

    # ---- shots: (name, first frame offset in seconds or frames), whips and handheld from camrig's plan
    shots_t, whip_in, handheld = [], set(), set()
    plan_end = None
    for p, off in plans:
        for d in json.load(open(p)):
            name = d.get("name", d.get("id"))
            shots_t.append((d["t0"] + off, name))
            if d.get("whip_in"):
                whip_in.add(name)
            if d.get("shake"):
                handheld.add(name)
            if "t1" in d:
                plan_end = max(plan_end or 0.0, d["t1"] + off)

    vfps = None
    if video:
        w, h, vfps = probe(src)
        if "fps" not in opts:                  # no --fps: the plan's times are taken at the file's own rate
            fps = vfps
        pattern, on_disk = None, None
        first = 1
    else:
        pattern, on_disk = frame_source(src)
        if not on_disk:
            sys.exit(f"no frames match {pattern}")
        w, h, _ = probe(pattern % on_disk[0])
        first = int(opts.get("first", on_disk[0]))

    starts = sorted((first + int(round(t * fps)), n) for t, n in shots_t)
    if "cuts" in opts:
        starts = sorted((int(f), f"@{int(f)}") for f in opts["cuts"].split(",") if f)
    if "last" in opts:
        last = int(opts["last"])
    elif plan_end is not None:
        last = first + int(round(plan_end * fps)) - 1
    elif video:
        last = None
    else:
        last = on_disk[-1]

    # ---- every frame present and whole
    report = {"source": os.path.abspath(src), "fps": fps, "black": [], "flash": [], "first_pop": [], "last_pop": [],
              "pop": [], "fast": [], "freeze": [], "flicker": []}
    if video:
        report["video_fps"] = vfps
    if not video:
        have = set(on_disk)
        missing = [f for f in range(first, last + 1) if f not in have]
        truncated = [f for f in range(first, last + 1) if f in have and not whole(pattern % f)]
        extra = [f for f in on_disk if f < first or f > last]
        report["frames"] = dict(first=first, last=last, count=last - first + 1, missing=missing, truncated=truncated)
        print(f"frames {first}-{last} ({last - first + 1}) from {pattern}")
        if extra:
            print(f"  ignored {len(extra)} frames outside that range ({extra[0]}..{extra[-1]})")
        if plan_end is not None and on_disk[-1] != last and "last" not in opts:
            print(f"  the plan ends on frame {last} but the frames on disk end on {on_disk[-1]}: check --fps")
        print("missing frames:", missing[:20] or "none", "" if len(missing) <= 20 else f"(+{len(missing) - 20})")
        print("truncated frames:", truncated[:20] or "none", "" if len(truncated) <= 20 else f"(+{len(truncated) - 20})")
        if missing or truncated:
            if "out" in opts:
                json.dump(report, open(opts["out"], "w"), indent=1)
            sys.exit(1)

    # ---- grey thumbnails, long side 96 px
    TW, TH = (max(1, round(96 * w / h)), 96) if h >= w else (96, max(1, round(96 * h / w)))
    scale = ["-vf", f"scale={TW}:{TH}:flags=area,format=gray", "-f", "rawvideo", "-"]
    if video:
        cmd = ["ffmpeg", "-v", "error", "-i", src, "-fps_mode", "passthrough", *scale]
    else:
        cmd = ["ffmpeg", "-v", "error", "-framerate", f"{fps:g}", "-start_number", str(first), "-i", pattern,
               "-frames:v", str(last - first + 1), *scale]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    P = TW * TH
    N = len(raw) // P
    g = [raw[i * P:(i + 1) * P] for i in range(N)]
    if video:
        last = first + N - 1
        report["frames"] = dict(first=first, last=last, count=N)
        print(f"{N} frames from {src} at {vfps:g} fps" + (f" (the plan's times at --fps {fps:g})" if fps != vfps else ""))
        if plan_end is not None and int(round(plan_end * fps)) != N:
            print(f"  the plan ends at {plan_end:.3f} s = {int(round(plan_end * fps))} frames: check the cut")
    elif N != last - first + 1:
        sys.exit(f"ffmpeg decoded {N} frames, expected {last - first + 1}")

    def mad(a, b):
        return sum(map(abs, map(sub, a, b))) / P

    luma = [sum(x) / P for x in g]
    step = [0.0] + [mad(g[i], g[i - 1]) for i in range(1, N)]         # step[i]: index i-1 to i

    # ---- shots as 0-based index ranges
    starts = [(f, n) for f, n in starts if first <= f <= last]
    if not starts or starts[0][0] != first:
        starts.insert(0, (first, "(start)" if starts else "film"))
    idx0 = [f - first for f, _ in starts]
    idx1 = idx0[1:] + [N]                                              # exclusive
    names = [n for _, n in starts]
    first_idx = set(idx0)
    have_cuts = bool(plans) or "cuts" in opts
    report["cuts"] = [dict(shot=n, frame=f) for f, n in starts]

    def shot_at(i):
        k = max(j for j in range(len(idx0)) if idx0[j] <= i)
        return names[k]

    def note(shot, kind):
        if kind == "first" and shot in whip_in:
            return "whip-in"
        if kind == "last":
            k = names.index(shot)
            if k + 1 < len(names) and names[k + 1] in whip_in:
                return "whip-out"
        return "handheld" if shot in handheld else ""

    run = None
    for i in range(N):
        if luma[i] < BLACK:
            run = run or [i, i]
            run[1] = i
        elif run:
            report["black"].append(run)
            run = None
    if run:
        report["black"].append(run)
    report["black"] = [dict(first=a + first, last=b + first, shot=shot_at(a) if shot_at(a) == shot_at(b)
                            else f"{shot_at(a)}..{shot_at(b)}") for a, b in report["black"]]

    for i in range(1, N - 1):
        if i in first_idx or (i + 1) in first_idx:                     # a shot's first or last frame: the cut
            continue
        a, b = step[i], step[i + 1]
        if min(a, b) > MIN_STEP:
            c = mad(g[i + 1], g[i - 1])
            if min(a, b) / (c + 0.5) > RATIO:
                s = shot_at(i)
                report["flash"].append(dict(frame=i + first, shot=s, into=round(a, 1), out=round(b, 1),
                                            across=round(c, 1), note=note(s, "")))

    def p98(i, j):
        """The 98th-percentile pixel change between two frames: what a small object's smear moves."""
        d = sorted(map(abs, map(sub, g[i], g[j])))
        return d[int(0.98 * (len(d) - 1))]

    def popped(a, b, pa, pb):
        return (a > MIN_STEP and a / (b + 0.5) > RATIO) or (pa >= MIN_P98 and pa / (pb + 2) > RATIO)

    pp = [0] + [p98(i, i - 1) for i in range(1, N)]                    # pp[i]: index i-1 to i, like step
    WHIP_IN_N, WHIP_OUT_N = max(1, round(0.23 * fps)), max(1, round(0.17 * fps))

    def inner_note(k, i):
        """Why frame index i of shot k may move hard on purpose (the same whip spans as check_cameras.py)."""
        if names[k] in whip_in and i - idx0[k] < WHIP_IN_N:
            return "whip-in"
        if k + 1 < len(names) and names[k + 1] in whip_in and idx1[k] - i <= WHIP_OUT_N:
            return "whip-out"
        return "handheld" if names[k] in handheld else ""

    # ---- smooth motion inside shots: the steps between a shot's own frames, away from its cuts
    NX, NY = (6, 8) if TH >= TW else (8, 6)                            # blocks of the thumbnail, 9 x 12 px
    BW, BH = TW // NX, TH // NY

    def blocks(i):
        """The step from index i-1 to i in each block: a limb or prop jumping moves a few blocks a lot, where a
        moving camera moves every block a little (a 40 px jump of a 400 px patch: 2.1x the film-wide p98 around it,
        6.9x in its own block)."""
        a, b, out = g[i - 1], g[i], []
        for by in range(NY):
            for bx in range(NX):
                t = 0
                for y in range(by * BH, by * BH + BH):
                    o = y * TW + bx * BW
                    t += sum(map(abs, map(sub, a[o:o + BW], b[o:o + BW])))
                out.append(t / (BW * BH))
        return out

    bstep = [None] + [blocks(i) for i in range(1, N)]
    flash_steps = {r["frame"] - first + d for r in report["flash"] for d in (0, 1)}
    medi = lambda v: sorted(v)[len(v) // 2]
    for k, (i0, e) in enumerate(zip(idx0, idx1)):
        lo, hi = i0 + 1, e - 1                     # the shot's first and last steps (first_pop and last_pop own them)
        big, after_freeze = [], set()
        for s in range(lo + 1, hi):
            nb = [j for j in range(max(lo, s - 5), min(hi, s + 5) + 1) if j != s]
            if len(nb) < 4:
                continue
            m, mp, a, pa = medi([step[j] for j in nb]), medi([pp[j] for j in nb]), step[s], pp[s]
            if have_cuts and s not in flash_steps and ((a > MIN_STEP and a > RATIO * (m + 0.5)) or
                                                      (pa >= MIN_P98 and pa > RATIO * (mp + 2))):
                big.append(s)
            thr = max(0.05, 0.08 * m)                # a step this small in a moving shot: nothing moved
            if m >= 0.8 and a <= thr and step[s - 1] >= max(0.4 * m, 2 * thr):
                run = 2 if (s + 1 < hi and step[s + 1] <= thr) else 1
                if s + run <= hi and step[s + run] >= 0.4 * m:
                    report["freeze"].append(dict(frame=s + first, frames=run, shot=names[k], step=round(a, 3),
                                                 around=round(m, 1), note=inner_note(k, s)))
                    after_freeze.add(s + run)        # the catch-up step after a hold is double: not a second fault
        local = {}                                   # step -> (block, ratio): one block jumping between calm frames
        for s in range(lo + 1, hi) if have_cuts else ():
            if s in flash_steps or s in after_freeze:
                continue
            for j in range(NX * NY):
                a = bstep[s][j]
                if a < 8:
                    continue
                nb = [bstep[t][j] for t in range(max(lo, s - 5), min(hi, s + 5) + 1) if t != s]
                if len(nb) < 4:
                    continue
                m = medi(nb)
                if a > 4 * (m + 1) and a > 4 * (max(bstep[s - 1][j], bstep[s + 1][j]) + 1):
                    if s not in local or a / (m + 1) > local[s][1]:
                        local[s] = (j, a / (m + 1))
        groups = []
        for s in big:
            if groups and s == groups[-1][-1] + 1:
                groups[-1].append(s)
            else:
                groups.append([s])
        covered = set()
        for grp in groups:
            s = grp[0]
            covered.update(range(grp[0] - 1, grp[-1] + 2))
            if len(grp) == 1:
                around, around_p = max(step[s - 1], step[s + 1]), max(pp[s - 1], pp[s + 1])
                if (step[s] > MIN_STEP and step[s] > RATIO * (around + 0.5)) or \
                        (pp[s] >= MIN_P98 and pp[s] > RATIO * (around_p + 2)):
                    report["pop"].append(dict(frame=s + first, shot=names[k], step=round(step[s], 1),
                                              around=round(around, 1), p98=[pp[s], around_p], note=inner_note(k, s)))
                    continue
            report["fast"].append(dict(frames=[grp[0] - 1 + first, grp[-1] + first], shot=names[k], steps=len(grp),
                                       biggest=round(max(step[j] for j in grp), 1), note=inner_note(k, s)))
        runs = []
        for s in sorted(set(local) - covered):
            if runs and s == runs[-1][-1] + 1:
                runs[-1].append(s)
            else:
                runs.append([s])
        for rn in runs:                              # where = the block's centre, as fractions of the frame
            j, r = max((local[t] for t in rn), key=lambda x: x[1])
            where = [round((j % NX + 0.5) / NX, 2), round((j // NX + 0.5) / NY, 2)]
            if len(rn) == 1:
                report["pop"].append(dict(frame=rn[0] + first, shot=names[k], block=round(r, 1), where=where,
                                          note=inner_note(k, rn[0])))
            else:                                    # several frames running: something small moving fast
                report["fast"].append(dict(frames=[rn[0] - 1 + first, rn[-1] + first], shot=names[k],
                                           steps=len(rn), block=round(r, 1), where=where, note=inner_note(k, rn[0])))
        run = []
        for s in range(lo, hi + 1):
            dl = luma[s] - luma[s - 1]
            if abs(dl) >= FLICKER and (not run or (dl > 0) != (run[-1][1] > 0)):
                run.append((s, dl))
                continue
            if len(run) >= 4:
                report["flicker"].append(dict(frames=[run[0][0] - 1 + first, run[-1][0] + first], shot=names[k],
                                              swings=len(run), size=round(max(abs(x[1]) for x in run), 1),
                                              note=inner_note(k, run[0][0])))
            run = [(s, dl)] if abs(dl) >= FLICKER else []
        if len(run) >= 4:
            report["flicker"].append(dict(frames=[run[0][0] - 1 + first, run[-1][0] + first], shot=names[k],
                                          swings=len(run), size=round(max(abs(x[1]) for x in run), 1),
                                          note=inner_note(k, run[0][0])))

    report["pop"].sort(key=lambda r: r["frame"])
    report["fast"].sort(key=lambda r: r["frames"][0])

    if have_cuts:
        for k, (i, e) in enumerate(zip(idx0, idx1)):
            if i + 2 < N and e - i >= 3:
                a, b, pa, pb = step[i + 1], step[i + 2], p98(i + 1, i), p98(i + 2, i + 1)
                if popped(a, b, pa, pb):
                    report["first_pop"].append(dict(frame=i + first, shot=names[k], first=round(a, 1),
                                                    second=round(b, 1), p98=[pa, pb], note=note(names[k], "first")))
            j = e - 1                                                  # the shot's last frame
            if j - 2 >= i:
                a, b, pa, pb = step[j], step[j - 1], p98(j, j - 1), p98(j - 1, j - 2)
                if popped(a, b, pa, pb):
                    report["last_pop"].append(dict(frame=j + first, shot=names[k], last=round(a, 1),
                                                   before=round(b, 1), p98=[pa, pb], note=note(names[k], "last")))
    report["luma_by_shot"] = {names[k]: round(sum(luma[a:b]) / max(1, b - a), 1) for k, (a, b) in
                              enumerate(zip(idx0, idx1))}

    for k in ("black", "flash", "first_pop", "last_pop", "pop", "fast", "freeze", "flicker"):
        rows = report[k]
        print(f"{k}: {len(rows)}" + ("" if have_cuts or k in ("black", "flash", "freeze", "flicker")
                                     else " (no cut list: not checked)"))
        for r in rows[:60]:
            if k == "black":
                print(f"   frames {r['first']}-{r['last']} ({r['shot']})")
            else:
                print("  ", {kk: v for kk, v in r.items() if v != ""})
    if "out" in opts:
        json.dump(report, open(opts["out"], "w"), indent=1)
        print("wrote", opts["out"])

    # ---- the sheet: every shot's middle frame
    if "sheet" in opts:
        mids = [(a + b - 1) // 2 for a, b in zip(idx0, idx1)]
        portrait = h >= w
        tw, th = (180, 320) if portrait else (320, 180)
        cols = min(12 if portrait else 6, len(mids))
        rows = math.ceil(len(mids) / cols)
        tile = f"scale={tw}:{th},tile={cols}x{rows}"
        if video and len(mids) <= SELECT_LIMIT:
            sel = "+".join(f"eq(n\\,{i})" for i in mids)
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", f"select={sel},{tile}", "-fps_mode", "passthrough",
                   "-frames:v", "1", "-q:v", "3", opts["sheet"]]
            subprocess.run(cmd, check=True)
        elif video:                                  # more shots than one select= takes: stills in chunks, then tiled
            with tempfile.TemporaryDirectory() as tmp:
                place = video_stills(src, mids, tmp)
                lst = os.path.join(tmp, "mid.ffconcat")
                with open(lst, "w") as fh:
                    fh.write("ffconcat version 1.0\n")
                    for i in mids:
                        path = place[i].replace("'", "'\\''")
                        fh.write(f"file '{path}'\nduration {1 / fps:.4f}\n")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-vf", tile,
                                "-frames:v", "1", "-q:v", "3", opts["sheet"]], check=True)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                lst = os.path.join(tmp, "mid.ffconcat")
                with open(lst, "w") as fh:
                    fh.write("ffconcat version 1.0\n")
                    for i in mids:
                        path = os.path.abspath(pattern % (i + first)).replace("'", "'\\''")
                        fh.write(f"file '{path}'\nduration {1 / fps:.4f}\n")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-vf", tile,
                                "-frames:v", "1", "-q:v", "3", opts["sheet"]], check=True)
        print(f"sheet: {opts['sheet']} ({cols} across, film order: " +
              ", ".join(f"{k + 1}={n}" for k, n in enumerate(names)) + ")")

    # ---- the flags sheet: each flag's frames (before, at, after), to look at every one
    if "flags" in opts:
        events = []
        for kind in ("flash", "first_pop", "last_pop", "pop", "freeze", "fast", "flicker"):
            for r in report[kind]:
                if "frame" in r:
                    i = r["frame"] - first
                    trio = (i - 1, i, i + 1) if kind != "last_pop" else (i - 2, i - 1, i)
                else:
                    a, b = r["frames"][0] - first, r["frames"][1] - first
                    trio = (a, (a + b) // 2, b)
                events.append((trio[1], kind, r["shot"], [min(max(x, 0), N - 1) for x in trio]))
        events.sort()
        events = events[:48]
        if not events:
            print("flags sheet: nothing flagged")
        else:
            idx = [x for ev in events for x in ev[3]]
            tw, th = (144, 256) if h >= w else (256, 144)
            with tempfile.TemporaryDirectory() as tmp:
                if video:                                # stills of the frames needed, then laid out in order
                    place = video_stills(src, idx, tmp)
                    files = [place[i] for i in idx]
                else:
                    files = [os.path.abspath(pattern % (i + first)) for i in idx]
                lst = os.path.join(tmp, "flags.ffconcat")
                with open(lst, "w") as fh:
                    fh.write("ffconcat version 1.0\n")
                    for path in files:
                        fh.write("file '" + path.replace("'", "'\\''") + f"'\nduration {1 / fps:.4f}\n")
                cols = 3 * min(4, len(events))
                rows = math.ceil(len(idx) / cols)
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-vf",
                                f"scale={tw}:{th},tile={cols}x{rows}:padding=2:color=white", "-frames:v", "1",
                                "-q:v", "3", opts["flags"]], check=True)
            print(f"flags sheet: {opts['flags']} ({len(events)} flags, 3 frames each (before, at, after), 4 a row: " +
                  ", ".join(f"{k + 1}={kind} {shot} {ev_mid + first}" for k, (ev_mid, kind, shot, _) in
                            enumerate(events)) + ")")


main()
