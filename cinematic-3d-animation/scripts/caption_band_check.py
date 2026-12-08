"""Every burned-in caption over the real frames, to catch what the brightness and face checks can't: text behind
text. A calendar's printed year, a display's numbers, a map's city labels or a title card under a caption turns both
into a jumble. On the electric airliner film (2026-11-19) the finished film's "on November 14" sat on the calendar
page's printed "2026", "On February 2, 2026" on the same year, "for about 400 kilometers" on the Xuzhou label and
"between nearby cities" on Qingdao, where the hops meet. caption_contrast and caption_face_check passed all four.

    python3 caption_band_check.py FRAMES CAPTIONS.json CAP_PNG OUTDIR [--n 3] [--stack] [--per 20] [--only 103,109]
    python3 caption_band_check.py FRAMES CAPTIONS.json CAP_PNG OUTDIR --scan 103,121 [--heights 0.06:0.80:0.01]

Needs numpy: on this Mac run it with Blender's /Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13.
FRAMES    the rendered frames as a printf pattern (renders/frames/f_%04d.png), numbered by film frame
CAPTIONS  a JSON list, one entry per caption in order, with f0 (its first frame) and f1 (the frame after its last)
CAP_PNG   the captions' full-frame RGBA PNGs as a pattern (renders/captions/cap_%04d.png), caption n = number n
OUTDIR    where the sheets go

Sheets (default): each caption is one row: its band (its box, 100 px above and below, full width) on its first,
middle and last frame (--n K: K frames evenly spaced; --stack: one full-width row per frame, to read small labels),
the caption laid over the frame as the finish lays it, its number top left. OUTDIR/capband_##.jpg, 1080 px wide.
Look at every row: no printed text, label, number or title behind any caption on any of its frames. The rows show a
few frames only, and a moving shot (a crane over a map, a push into a calendar) can carry a label through between
them: scan those captions too.

--scan: for each caption, over every frame it is on, with the caption moved to each height (its centre, as a
fraction of the frame from the top):
  white   how many frames have more than 30 near-white pixels (every channel over 222: labels, city dots, thin white
          lines) under its letters (dilated 6 px), and the most in one frame
  detail  the worst frame's share of the letters' area that is local detail (more than 10 grey levels off the 9x9
          mean): dark print on a light page, edges, rings
A clear height has 0 white frames and under 2 % detail (dark print shows only in detail: the airliner's calendar
caption scored 0 white frames and 20.5 % detail where it sat on the printed "2026"). The airliner's moves came out of this: both calendar dates to
6.8 % from the top (the wall above the binding; from 8 % the binding's rings came into the band as E49 pushed in), all
three map captions to 41.5 % (the only height no label touched in E55's crane). Look at the new height over the
frames (move the caption, render its PNG, run the sheets) before the finish: a free band can still cover the shot's
subject, and keep one height through a shot so a caption doesn't jump mid-shot.
"""
import json, os, subprocess, sys
import numpy as np

if len(sys.argv) < 5:
    sys.exit(__doc__)
FR, CAPS_JSON, PNG, OUT = sys.argv[1:5]
CAPS = json.load(open(CAPS_JSON))
args = sys.argv[5:]


def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default


PER = int(opt("--per", 20))
NS = int(opt("--n", 3))
STACK = "--stack" in args
ONLY = [int(x) for x in opt("--only").split(",")] if opt("--only") else None
SCAN = [int(x) for x in opt("--scan").split(",")] if opt("--scan") else None
PAD, SEP = 100, 6

# a 5x7 bitmap digit font for the row numbers (this Mac's ffmpeg has no drawtext)
DIG = {"0": "01110100011001110101110011000101110", "1": "00100011000010000100001000010001110",
       "2": "01110100010000100010001000100011111", "3": "11111000100010000010000011000101110",
       "4": "00010001100101010010111110001000010", "5": "11111100001111000001000011000101110",
       "6": "00110010001000011110100011000101110", "7": "11111000010001000100010000100001000",
       "8": "01110100011000101110100011000101110", "9": "01110100011000101111000010001001100"}


def stamp(img, text, x, y, px=9):
    img[y:y + 9 * px, x:x + len(text) * 6 * px + px] = 0
    for k, ch in enumerate(text):
        for b, bit in enumerate(DIG[ch]):
            if bit == "1":
                r, q = divmod(b, 5)
                yy, xx = y + px + r * px, x + px + (k * 6 + q) * px
                img[yy:yy + px, xx:xx + px] = (255, 220, 0)


def raw(path, fmt, ch, crop=None):
    vf = ["-vf", "crop={2}:{3}:{0}:{1}".format(*crop)] if crop else []
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, *vf, "-f", "rawvideo", "-pix_fmt", fmt, "-"],
                         capture_output=True, check=True).stdout
    return out


def size(path):
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True).stdout.strip().split(",")
    return int(o[0]), int(o[1])


W, H = size(PNG % 1)


def cap_rgba(i):
    return np.frombuffer(raw(PNG % i, "rgba", 4), np.uint8).reshape(H, W, 4).astype(np.float32)


def frame(f, crop=None):
    w, h = (crop[2], crop[3]) if crop else (W, H)
    return np.frombuffer(raw(FR % f, "rgb24", 3, crop), np.uint8).reshape(h, w, 3).astype(np.float32)


def boxmean(a, r):
    c = np.cumsum(np.cumsum(np.pad(a, ((r + 1, r), (r + 1, r)), mode="edge"), 0), 1)
    return (c[2 * r + 1:, 2 * r + 1:] - c[:-2 * r - 1, 2 * r + 1:] - c[2 * r + 1:, :-2 * r - 1]
            + c[:-2 * r - 1, :-2 * r - 1]) / (2 * r + 1) ** 2


def scan(i):
    c = CAPS[i - 1]
    letters = cap_rgba(i)[..., 3] > 100
    ys = np.nonzero(letters.any(axis=1))[0]
    now = (ys[0] + ys[-1]) // 2
    d = letters.copy()
    for _ in range(6):
        d = d | np.roll(d, 1, 0) | np.roll(d, -1, 0) | np.roll(d, 1, 1) | np.roll(d, -1, 1)
    a, b, s = (float(x) for x in opt("--heights", "0.06:0.80:0.01").split(":"))
    heights = [round(a + k * s, 4) for k in range(int(round((b - a) / s)) + 1)]
    masks = {y: np.roll(d, int(round(y * H)) - now, axis=0) for y in heights}
    white = {y: [] for y in heights}
    detail = {y: 0.0 for y in heights}
    for f in range(c["f0"], c["f1"]):
        fr = frame(f)
        wm = fr.min(axis=2) > 222
        g = fr.mean(axis=2)
        dm = np.abs(g - boxmean(g, 4)) > 10
        for y, m in masks.items():
            white[y].append(int((wm & m).sum()))
            detail[y] = max(detail[y], float((dm & m).sum()) / m.sum())
    print(f"caption {i} {c.get('text', '')!r} frames {c['f0']}-{c['f1'] - 1}, now centred at {now / H:.3f}")
    clear = []
    for y in heights:
        v = np.array(white[y])
        n = int((v > 30).sum())
        print(f"  {y:.3f}  white: {n:3d} frames (max {v.max():5d} px)  detail: {detail[y] * 100:5.1f} %")
        if n == 0:
            clear.append((round(detail[y] * 100, 1), y))
    good = [(dd, y) for dd, y in sorted(clear) if dd < 2.0]
    print("  clear heights (no white label in any frame, detail under 2 %):",
          [f"{y:.3f} ({dd} %)" for dd, y in good[:8]] or "none; least detail without white labels: "
          + str([f"{y:.3f} ({dd} %)" for dd, y in sorted(clear)[:4]]))


def sheets():
    rows, labels = [], []
    for i, c in enumerate(CAPS, 1):
        if ONLY and i not in ONLY:
            continue
        cap = cap_rgba(i)
        ys = np.nonzero(cap[..., 3].max(axis=1) > 8)[0]
        y0, y1 = max(0, int(ys[0]) - PAD), min(H, int(ys[-1]) + PAD)
        capb = cap[y0:y1]
        alpha = capb[..., 3:] / 255.0
        f0, f1 = c["f0"], c["f1"] - 1
        tiles = []
        for f in sorted(set(f0 + round(k * (f1 - f0) / max(1, NS - 1)) for k in range(NS))):
            tiles.append(capb[..., :3] * alpha + frame(f, (0, y0, W, y1 - y0)) * (1 - alpha))
            tiles.append(np.full((y1 - y0, SEP, 3), 255.0, np.float32))
        if STACK:
            for t in tiles[0::2]:
                rows.append(t)
                labels.append(i)
        else:
            rows.append(np.concatenate(tiles[:-1], axis=1))
            labels.append(i)
    os.makedirs(OUT, exist_ok=True)
    tag = (f"_only{ONLY[0]}-{ONLY[-1]}_n{NS}" if ONLY else "") + ("_stack" if STACK else "")
    for s in range(0, len(rows), PER):
        chunk, lab = rows[s:s + PER], labels[s:s + PER]
        wmax = max(r.shape[1] for r in chunk)
        parts, ys, y = [], [], 0
        for r in chunk:
            if r.shape[1] < wmax:
                r = np.concatenate([r, np.zeros((r.shape[0], wmax - r.shape[1], 3), np.float32)], axis=1)
            ys.append(y)
            parts += [r, np.full((SEP * 2, wmax, 3), (200.0, 30.0, 30.0), np.float32)]
            y += r.shape[0] + SEP * 2
        sheet = np.concatenate(parts, axis=0).clip(0, 255).astype(np.uint8)
        for n, yy in zip(lab, ys):
            stamp(sheet, str(n), 12, yy + 12)
        sh, sw = sheet.shape[:2]
        name = os.path.join(OUT, f"capband{tag}_{s // PER + 1:02d}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{sw}x{sh}",
                        "-i", "-", "-vf", "scale=1080:-2:flags=area", "-q:v", "3", name],
                       input=sheet.tobytes(), check=True)
        print(name, "captions", lab[0], "-", lab[-1])


if SCAN:
    for i in SCAN:
        scan(i)
else:
    sheets()
