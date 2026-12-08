"""Every overlay graphic (stat cards, counters, titles, words: the gfx overlay) over the picture under it, on every
frame it is on screen, to catch a card sitting on something printed in the film: a map's city labels and pins, a
calendar's numbers, a sign, a display, a title. On the Haramain tunnel Short (2026-11-26) W05's "20-25 km" card sat
on the 3D map's MECCA pin and label for the whole shot, and its label line ran into MECCA at the end; the gfx contact
sheets showed only its entry, landed and exit frames, and caption_band_check only tests captions. It was found on the
final frames and moved 631 px up (gfx.py dy 751 -> 120). Run this before the finish, and in its box mode before the
gfx and film renders.

Needs numpy: on this Mac run it with Blender's /Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13.

After the gfx render, over the rendered film frames (the usual run, before the finish):
    python3 gfx_band_check.py OUTDIR --frames 'renders/frames/f_%04d.png' --gfx 'renders/gfx/g_%04d.png'
        [--json renders/gfx/gfx_frames.json] [--only W05,B12] [--step 1] [--scan [W05,...]]
Before the gfx render, from each element's box (or one test PNG of it), over film frames or review stills:
    python3 gfx_band_check.py OUTDIR --frames 'renders/frames/f_%04d.png' --boxes gfx_boxes.json
    python3 gfx_band_check.py OUTDIR --stills review/stills --boxes gfx_boxes.json
Before the film render too: inside Blender, on the film scene, render the stills first (the scene's engine at
--width, --samples, no motion blur; every --step frames of each element plus its first and last; stills already in
the folder are kept), then check them:
    blender -b film.blend --factory-startup -P gfx_band_check.py -- OUTDIR --render-stills OUTDIR/stills
        --boxes gfx_boxes.json [--step 4] [--width 540] [--samples 16]

--frames   the film frames as a printf pattern, numbered by film frame
--stills   a folder of review stills of any size: each name ends in its film frame (f_2140.png, W05_2140.png), or
           the folder has cam_stills.py's index.txt ("000.jpg  W05  frame 2140 ...")
--gfx      the overlay frames (full-frame RGBA PNGs, straight alpha) as a printf pattern; --json (default
           gfx_frames.json beside them) names the elements: "elements": [{name, f_first, f_last}] (or f0/f1).
           Without a JSON every run of consecutive overlay frames is one element.
--boxes    a JSON list (or {"elements": [...]}), one entry per element: name, f0, f1 (its first and last frame on
           screen) and either "box": [x0, y0, x1, y1] in film pixels from the top left (or fractions 0-1) round the
           card's outer edge, shadow included, or "png": one rendered frame of it (a gfx test still, full frame,
           transparent); "dx"/"dy" move it (film px). Every frame of the element is tested with that one footprint.
--film-size WxH  the film's size, which --boxes pixels refer to (default: the frames, the overlay, the PNG, the
           scene's render size, else 1080x1920)
--only     these elements; --step N tests every Nth frame (default 1: all of them; stills: every still)
--pad      px of clearance round the graphic, in film px (default 10 on a 1080 px short side, scaled)
--scan     for each flagged element (or the ones named), moves its footprint through --dy A:B:S (default
           -1200:1200:10 film px) and --dx A:B:S (default 0) on all its tested frames and lists the clear offsets,
           nearest first; [outside the Shorts safe area] marks a move past x 8-80 % / y 12-70 % (--safe x0,y0,x1,y1)

What counts as under the graphic: the overlay's pixels with alpha over 40 (letters, bars, card fill and the dense part
of its drop shadow), grown by --pad. On every tested frame, under that footprint:
  WHITE   near-white pixels (every channel over 222) that stand out from their surroundings (30 levels over their
          21x21 mean, at 1080 px): label text, city dots and pins, white lines and print. A hazy sky or a white wall
          is near-white too but stands out nowhere: before this rule five of the tunnel Short's cards over pale skies
          came up with 15,000-50,000 white pixels. A frame hits with more than 30 (on a 1080 x 1920 frame; scaled to
          the frame's area, at least 4).
  PRINT   dark marks on a light surface (luminance 48 levels under its 9x9 mean, where the 15x15 mean is over 180):
          a calendar's print, a sign, a page. A frame hits with more than 60 (scaled likewise).
  detail  the share of the footprint with local detail (10 grey levels off the 9x9 mean), listed only: terrain and
          textures score 8-25 %, so it can't tell a label from a mountain; the sheet shows what it is.
"!!" marks an element with any frame that hits. Measured on W05 (63 frames tested): MECCA's label and pin hit 54
frames before the move (up to 1,686 white pixels), and none after it, where only the pale route line (channels
190-214) passes behind the number. Its detail share was 8-10 % before and 10-22 % after: it decides nothing on a map.
Its box over 17 review stills (540 px, rendered by --render-stills in 40 s) hits all 17 before the move and none
after. Over all 20 of the film's final cards (1,481 frames, about 6-9 min) it flags three where a white line or dot
runs under the text: B12's route marker under the counter, L03's route line through TAKLAMAKAN (2 frames), E01's
region outline under SEA OF DEATH. Those are for an eye to judge: a line drawn to run under its title can stay.

Writes OUTDIR/gfx_band.json (per element: frames tested, the frames that hit, the worst of each kind, clear offsets)
and one sheet row per element in OUTDIR/gfxband_##.jpg: its area (the footprint's box plus 120 px) on its first,
middle and last tested frame and its worst WHITE and PRINT frames, the graphic laid over the frame (a box is drawn as
a cyan outline), the pixels that hit tinted red, the element's name and the frame stamped. Look at every row: a label
just beside a card counts too, and in a moving shot a label can pass under a card between tested frames (test every
frame of those). Move a flagged card to an offset the scan finds clear on all its frames, inside the safe area and
off the shot's subject, re-render that element and run this again.
"""
import json, os, re, subprocess, sys
import numpy as np

IN_BLENDER = False
try:
    import bpy                                   # inside Blender for --render-stills
    IN_BLENDER = True
except ImportError:
    pass

if IN_BLENDER:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
else:
    argv = sys.argv[1:]
if not argv or argv[0].startswith("--"):
    sys.exit(__doc__)
OUT = os.path.abspath(argv[0])
opts, i = {}, 1
while i < len(argv):
    a = argv[i]
    if a.startswith("--"):
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            opts[a[2:]] = argv[i + 1]
            i += 2
        else:
            opts[a[2:]] = True
            i += 1
    else:
        i += 1

def printf(pat):
    """Blender's f_####.png as printf's f_%04d.png."""
    return re.sub(r"#+", lambda m: f"%0{len(m.group(0))}d", pat) if pat and "#" in pat else pat


FRAMES = printf(opts.get("frames"))
STILLS = opts.get("stills") or opts.get("render-stills")
GFX = printf(opts.get("gfx"))
BOXES = opts.get("boxes")
if not (FRAMES or STILLS) or not (GFX or BOXES):
    sys.exit("gfx_band_check: give --frames, --stills or --render-stills, and --gfx or --boxes\n\n" + __doc__)
ONLY = {s.strip() for s in str(opts.get("only", "")).split(",") if s.strip()}
STEP = max(1, int(opts.get("step", 4 if opts.get("render-stills") else 1)))
A_MIN = 40                                       # alpha over this (of 255) is drawn: ink, fill, dense shadow
WHITE_LV, WHITE_N = 222, 30                      # near-white level; pixels on a 1080 x 1920 frame for a hit
WHITE_R, WHITE_STAND = 10, 30                    # ... standing out this far over its 21x21 mean (at 1080 px)
PRINT_DROP, PRINT_SURF, PRINT_N = 48, 180, 60    # a dark mark this far under its 9x9 mean, on a surface this light
DETAIL_LV = 10
SAFE = tuple(float(v) for v in str(opts.get("safe", "0.08,0.12,0.80,0.70")).split(","))
REF_AREA = 1080 * 1920


def rng(spec, default):
    a, b, s = (float(x) for x in str(spec or default).split(":"))
    n = int(round((b - a) / s)) if s else 0
    return [int(round(a + k * s)) for k in range(n + 1)]


# ------------------------------------------------------------------------------------------------ images
def size(path):
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True).stdout.strip().split(",")
    return int(o[0]), int(o[1])


def load(path, ch):
    w, h = size(path)
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt",
                          {3: "rgb24", 4: "rgba"}[ch], "-"], capture_output=True, check=True).stdout
    return np.frombuffer(out, np.uint8).reshape(h, w, ch).astype(np.float32)


def boxmean(a, r):
    c = np.cumsum(np.cumsum(np.pad(a, ((r + 1, r), (r + 1, r)), mode="edge"), 0), 1)
    return (c[2 * r + 1:, 2 * r + 1:] - c[:-2 * r - 1, 2 * r + 1:] - c[2 * r + 1:, :-2 * r - 1]
            + c[:-2 * r - 1, :-2 * r - 1]) / (2 * r + 1) ** 2


def dilate(m, r):
    """Grow a mask by r px (a square), without wrapping round the frame's edges."""
    if r <= 0:
        return m.copy()
    c = np.cumsum(np.cumsum(np.pad(m.astype(np.int32), ((r + 1, r), (r + 1, r))), 0), 1)
    s = c[2 * r + 1:, 2 * r + 1:] - c[:-2 * r - 1, 2 * r + 1:] - c[2 * r + 1:, :-2 * r - 1] + c[:-2 * r - 1, :-2 * r - 1]
    return s > 0


def resample(img, w, h):
    """Nearest-neighbour resize (a mask or an image) to w x h."""
    if img.shape[:2] == (h, w):
        return img
    ys = np.minimum((np.arange(h) * img.shape[0] / h).astype(int), img.shape[0] - 1)
    xs = np.minimum((np.arange(w) * img.shape[1] / w).astype(int), img.shape[1] - 1)
    return img[np.ix_(ys, xs)]


def shift(m, dx, dy):
    """Move an image by whole pixels, filling with zeros (nothing wraps round)."""
    if not dx and not dy:
        return m
    out = np.zeros_like(m)
    h, w = m.shape[:2]
    ys0, ys1, xs0, xs1 = max(0, dy), min(h, h + dy), max(0, dx), min(w, w + dx)
    if ys1 > ys0 and xs1 > xs0:
        out[ys0:ys1, xs0:xs1] = m[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    return out


def marks(fr, short):
    """The WHITE, PRINT and detail masks of a frame or a crop of it (H x W x 3, 0-255; short = the whole frame's
    short side, which scales the window). WHITE keeps only near-white pixels that
    stand out from their surroundings (a hazy sky or a white wall is near-white too, but nothing stands out)."""
    lum = fr[..., 0] * 0.2126 + fr[..., 1] * 0.7152 + fr[..., 2] * 0.0722
    r = max(2, int(round(WHITE_R * short / 1080)))
    white = (fr.min(axis=2) > WHITE_LV) & (lum > boxmean(lum, r) + WHITE_STAND)
    prt = (lum < boxmean(lum, 4) - PRINT_DROP) & (boxmean(lum, 7) > PRINT_SURF)
    g = fr.mean(axis=2)
    return white, prt, np.abs(g - boxmean(g, 4)) > DETAIL_LV


# a 5x7 bitmap font for the labels (this Mac's ffmpeg has no drawtext)
GLYPH = {"0": "01110100011001110101110011000101110", "1": "00100011000010000100001000010001110",
         "2": "01110100010000100010001000100011111", "3": "11111000100010000010000011000101110",
         "4": "00010001100101010010111110001000010", "5": "11111100001111000001000011000101110",
         "6": "00110010001000011110100011000101110", "7": "11111000010001000100010000100001000",
         "8": "01110100011000101110100011000101110", "9": "01110100011000101111000010001001100",
         "A": "01110100011000111111100011000110001", "B": "11110100011000111110100011000111110",
         "C": "01110100011000010000100001000101110", "D": "11110100011000110001100011000111110",
         "E": "11111100001000011110100001000011111", "F": "11111100001000011110100001000010000",
         "G": "01110100011000010111100011000101111", "H": "10001100011000111111100011000110001",
         "I": "01110001000010000100001000010001110", "J": "00111000100001000010000101001001100",
         "K": "10001100101010011000101001001010001", "L": "10000100001000010000100001000011111",
         "M": "10001110111010110101100011000110001", "N": "10001100011100110101100111000110001",
         "O": "01110100011000110001100011000101110", "P": "11110100011000111110100001000010000",
         "Q": "01110100011000110001101011001001101", "R": "11110100011000111110101001001010001",
         "S": "01111100001000001110000010000111110", "T": "11111001000010000100001000010000100",
         "U": "10001100011000110001100011000101110", "V": "10001100011000110001100010101000100",
         "W": "10001100011000110101101011010101010", "X": "10001100010101000100010101000110001",
         "Y": "10001100010101000100001000010000100", "Z": "11111000010001000100010001000011111",
         " ": "0" * 35, "-": "00000000000000011111000000000000000", "_": "00000000000000000000000000000011111",
         ".": "00000000000000000000000000110001100", "!": "00100001000010000100001000000000100",
         "+": "00000001000010011111001000010000000"}


def stamp(img, text, x, y, px=3, colour=(255, 220, 0)):
    text = "".join(ch if ch in GLYPH else " " for ch in str(text).upper())
    h, w = img.shape[:2]
    img[y:min(h, y + 9 * px), x:min(w, x + len(text) * 6 * px + px)] = 0
    for k, ch in enumerate(text):
        for b, bit in enumerate(GLYPH[ch]):
            if bit == "1":
                r, q = divmod(b, 5)
                yy, xx = y + px + r * px, x + px + (k * 6 + q) * px
                if yy + px <= h and xx + px <= w:
                    img[yy:yy + px, xx:xx + px] = colour


def save_jpg(img, path, width=None):
    h, w = img.shape[:2]
    vf = ["-vf", f"scale={width}:-2:flags=area"] if width and width != w else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-i", "-", *vf, "-q:v", "3", path], input=np.clip(img, 0, 255).astype(np.uint8).tobytes(),
                   check=True)


# ------------------------------------------------------------------------------------------------ elements
def load_elements():
    els = []
    if BOXES:
        base = os.path.dirname(os.path.abspath(BOXES))
        data = json.load(open(BOXES))
        for e in (data.get("elements", []) if isinstance(data, dict) else data):
            f0, f1 = e.get("f0", e.get("f_first")), e.get("f1", e.get("f_last"))
            if f0 is None or f1 is None:
                sys.exit(f"gfx_band_check: element {e.get('name')} has no f0/f1")
            el = dict(name=str(e["name"]), f0=int(f0), f1=int(f1), dx=float(e.get("dx", 0)), dy=float(e.get("dy", 0)))
            if "png" in e:
                p = e["png"]
                el["png"] = p if os.path.isabs(p) or os.path.exists(p) else os.path.join(base, p)
            elif "box" in e:
                el["box"] = [float(v) for v in e["box"]]
            else:
                sys.exit(f"gfx_band_check: element {el['name']} needs a box or a png")
            els.append(el)
        return els
    js = opts.get("json") or os.path.join(os.path.dirname(GFX), "gfx_frames.json")
    if os.path.exists(js):
        data = json.load(open(js))
        for e in (data.get("elements", []) if isinstance(data, dict) else data):
            f0, f1 = e.get("f_first", e.get("f0")), e.get("f_last", e.get("f1"))
            if f0 is not None and f1 is not None:
                els.append(dict(name=str(e.get("name", f"G{f0}")), f0=int(f0), f1=int(f1), dx=0.0, dy=0.0))
        return els
    folder = os.path.dirname(GFX) or "."
    rx = re.compile("^" + re.escape(os.path.basename(GFX)).replace(re.escape("%04d"), r"(\d{4})") + "$")
    have = sorted(int(m.group(1)) for m in (rx.match(n) for n in os.listdir(folder)) if m)
    run = []
    for f in have + [None]:
        if run and (f is None or f != run[-1] + 1):
            els.append(dict(name=f"G{run[0]}", f0=run[0], f1=run[-1], dx=0.0, dy=0.0))
            run = []
        if f is not None:
            run.append(f)
    return els


def still_frames(folder):
    """{film frame: path} for a folder of stills."""
    out = {}
    if not os.path.isdir(folder):
        return out
    idx = os.path.join(folder, "index.txt")
    if os.path.exists(idx):
        for line in open(idx):
            m = re.match(r"\s*(\S+\.(?:png|jpg|jpeg))\s.*?frame\s+(\d+)", line, re.I)
            if m and os.path.exists(os.path.join(folder, m.group(1))):
                out[int(m.group(2))] = os.path.join(folder, m.group(1))
    for n in sorted(os.listdir(folder)):
        m = re.match(r"^(?:.*?[_\-.])?(\d+)\.(?:png|jpg|jpeg)$", n, re.I)
        if m and not (os.path.exists(idx) and re.match(r"^\d{3}\.", n)):
            out.setdefault(int(m.group(1)), os.path.join(folder, n))
    return out


def film_size(els):
    if opts.get("film-size"):
        w, h = (int(v) for v in str(opts["film-size"]).lower().split("x"))
        return w, h
    if IN_BLENDER:
        r = bpy.context.scene.render
        return round(r.resolution_x * r.resolution_percentage / 100), round(r.resolution_y * r.resolution_percentage / 100)
    for e in els:
        for f in (e["f0"], (e["f0"] + e["f1"]) // 2, e["f1"]):
            for pat in (FRAMES, GFX):
                if pat and os.path.exists(pat % f):
                    return size(pat % f)
        if e.get("png") and os.path.exists(e["png"]):
            return size(e["png"])
    return 1080, 1920


# ------------------------------------------------------------------------------------------------ stills in Blender
def render_stills(folder, els):
    sc = bpy.context.scene
    os.makedirs(folder, exist_ok=True)
    cams = sorted(((m.frame, m.camera) for m in sc.timeline_markers if m.camera), key=lambda t: t[0])
    r = sc.render
    w = int(opts.get("width", 540))
    aspect = (r.resolution_x * r.pixel_aspect_x) / (r.resolution_y * r.pixel_aspect_y)
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, int(round(w / aspect / 2)) * 2, 100
    r.use_border = False
    samples = int(opts.get("samples", 16))
    if r.engine.startswith("BLENDER_EEVEE"):
        sc.eevee.taa_render_samples = samples
    elif r.engine == "CYCLES":
        sc.cycles.samples = samples
    r.use_motion_blur = False
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    want = set()
    for e in els:
        want.update(range(e["f0"], e["f1"] + 1, STEP))
        want.update((e["f0"], e["f1"]))
    done = 0
    for f in sorted(want):
        path = os.path.join(folder, f"f_{f:04d}.png")
        if os.path.exists(path) and os.path.getsize(path) > 0:
            continue
        cam = None
        for mf, c in cams:
            if mf <= f:
                cam = c
        sc.frame_set(f)
        if cam is not None:
            sc.camera = cam
        r.filepath = path
        bpy.ops.render.render(write_still=True)
        done += 1
    print(f"gfx_band_check: {done} stills rendered into {folder} ({len(want)} wanted)", flush=True)


# ------------------------------------------------------------------------------------------------ the check
class Element:
    def __init__(self, e, film):
        self.e, self.name, self.f0, self.f1 = e, e["name"], e["f0"], e["f1"]
        self.fw, self.fh = film
        self.png = load(e["png"], 4) if e.get("png") else None

    def overlay(self, f):
        """The graphic's RGBA at film size for frame f (None when it has none), or None with a box."""
        if self.png is not None:
            rgba = self.png
        elif "box" in self.e:
            return None
        else:
            p = GFX % f
            if not os.path.exists(p):
                return False
            rgba = load(p, 4)
        k = self.fw / rgba.shape[1]
        return shift(rgba, int(round(self.e["dx"] / k)), int(round(self.e["dy"] / k)))

    def footprint(self, rgba, w, h):
        """(footprint grown by the pad, drawn mask) on a w x h frame."""
        s = w / self.fw
        pad = float(opts["pad"]) if "pad" in opts else 10.0 * min(self.fw, self.fh) / 1080.0
        if rgba is not None:
            drawn = resample(rgba[..., 3] > A_MIN, w, h)
        else:
            x0, y0, x1, y1 = self.e["box"]
            if max(self.e["box"]) <= 1.0:
                x0, x1, y0, y1 = x0 * self.fw, x1 * self.fw, y0 * self.fh, y1 * self.fh
            x0, x1 = (x0 + self.e["dx"]) * s, (x1 + self.e["dx"]) * s
            y0, y1 = (y0 + self.e["dy"]) * s, (y1 + self.e["dy"]) * s
            drawn = np.zeros((h, w), bool)
            drawn[max(0, int(y0)):max(0, int(np.ceil(y1))), max(0, int(x0)):max(0, int(np.ceil(x1)))] = True
        return dilate(drawn, int(round(pad * s))), drawn


def bg_path(f, stills):
    if stills is not None:
        return stills.get(f)
    p = FRAMES % f
    return p if os.path.exists(p) else None


def check(el, stills):
    frames = sorted(stills) if stills is not None else list(range(el.f0, el.f1 + 1))
    frames = [f for f in frames if el.f0 <= f <= el.f1]
    if stills is None:
        frames = [f for k, f in enumerate(frames) if k % STEP == 0 or f == el.f1]
    rows = []
    for f in frames:
        bp = bg_path(f, stills)
        if bp is None:
            continue
        rgba = el.overlay(f)
        if rgba is False:
            continue
        fr = load(bp, 3)
        h, w = fr.shape[:2]
        foot, drawn = el.footprint(rgba, w, h)
        if not foot.any():
            continue
        ys, xs = np.nonzero(foot)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        m = max(8, int(round(WHITE_R * min(h, w) / 1080)) + 1)   # every window round a footprint pixel is whole
        a0, a1, b0, b1 = max(0, y0 - m), min(h, y1 + m), max(0, x0 - m), min(w, x1 + m)
        white, prt, detail = marks(fr[a0:a1, b0:b1], min(h, w))
        fc = foot[a0:a1, b0:b1]
        k = (w * h) / REF_AREA
        wn, pn = int((white & fc).sum()), int((prt & fc).sum())
        rows.append(dict(f=f, white=wn, print=pn, detail=round(100 * float((detail & fc).sum()) / fc.sum(), 1),
                         hit_w=wn > max(4, WHITE_N * k), hit_p=pn > max(4, PRINT_N * k), bg=bp,
                         area=int(drawn.sum()), box=(int(y0), int(y1), int(x0), int(x1))))
    return rows


def scan(el, rows):
    """Clear offsets for the element over all its tested frames, nearest first."""
    offs = [(dx, dy) for dy in rng(opts.get("dy"), "-1200:1200:10") for dx in rng(opts.get("dx"), "0:0:1")]
    hits, inside, safe = {o: 0 for o in offs}, {o: True for o in offs}, {o: True for o in offs}
    for r in rows:
        fr = load(r["bg"], 3)
        h, w = fr.shape[:2]
        s = w / el.fw
        white, prt, _ = marks(fr, min(h, w))
        foot, drawn = el.footprint(el.overlay(r["f"]), w, h)
        ys, xs = np.nonzero(foot)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        fc = foot[y0:y1, x0:x1]
        dys, dxs = np.nonzero(drawn)
        k = (w * h) / REF_AREA
        for o in offs:
            ox, oy = int(round(o[0] * s)), int(round(o[1] * s))
            a0, a1, b0, b1 = y0 + oy, y1 + oy, x0 + ox, x1 + ox
            if a0 < 0 or b0 < 0 or a1 > h or b1 > w:
                inside[o] = False
                continue
            if len(dys) and (dys.min() + oy < SAFE[1] * h or dys.max() + oy > SAFE[3] * h or
                             dxs.min() + ox < SAFE[0] * w or dxs.max() + ox > SAFE[2] * w):
                safe[o] = False
            if int((white[a0:a1, b0:b1] & fc).sum()) > max(4, WHITE_N * k) or \
                    int((prt[a0:a1, b0:b1] & fc).sum()) > max(4, PRINT_N * k):
                hits[o] += 1
    clear = sorted((abs(o[0]) + abs(o[1]), o) for o in offs if inside[o] and hits[o] == 0)
    return [dict(dx=o[0], dy=o[1], safe=safe[o]) for _, o in clear], sum(inside.values())


def tile(el, r, label, box):
    fr = load(r["bg"], 3)
    h, w = fr.shape[:2]
    rgba = el.overlay(r["f"])
    foot, drawn = el.footprint(rgba, w, h)
    white, prt, _ = marks(fr, min(h, w))
    img = fr.copy()
    if rgba is not None:
        ov = resample(rgba, w, h)
        a = ov[..., 3:] / 255.0
        img = ov[..., :3] * a + img * (1 - a)
    else:
        img[dilate(drawn, max(1, w // 540)) & ~drawn] = (0, 255, 255)
    hit = (white | prt) & foot
    img[hit] = img[hit] * 0.3 + np.array([255.0, 0.0, 0.0]) * 0.7
    y0, y1, x0, x1 = box
    m = int(round(120 * w / el.fw))
    crop = img[max(0, y0 - m):min(h, y1 + m), max(0, x0 - m):min(w, x1 + m)].copy()
    stamp(crop, label, 4, 4, max(2, int(round(3 * w / 1080))))
    return crop


def main():
    els = [e for e in load_elements() if not ONLY or e["name"] in ONLY]
    if not els:
        sys.exit("gfx_band_check: no elements")
    os.makedirs(OUT, exist_ok=True)
    film = film_size(els)                        # before the stills change the render size
    if opts.get("render-stills"):
        if not IN_BLENDER:
            sys.exit("gfx_band_check: --render-stills runs inside Blender (blender -b film.blend -P ...)")
        render_stills(os.path.abspath(opts["render-stills"]), els)
    stills = still_frames(os.path.abspath(STILLS)) if STILLS else None
    scan_all = opts.get("scan") is True
    scan_these = set() if scan_all or not opts.get("scan") else {s.strip() for s in str(opts["scan"]).split(",")}
    report, sheet_rows, n_flag = [], [], 0
    for e in els:
        el = Element(e, film)
        rows = check(el, stills)
        if not rows:
            print(f"   {el.name:8s} frames {el.f0}-{el.f1}: nothing to test (no picture or no graphic)", flush=True)
            report.append(dict(name=el.name, f0=el.f0, f1=el.f1, tested=0))
            continue
        hw, hp = [r for r in rows if r["hit_w"]], [r for r in rows if r["hit_p"]]
        ww, wp = max(rows, key=lambda r: r["white"]), max(rows, key=lambda r: r["print"])
        bad = bool(hw or hp)
        n_flag += bad
        print(f"{'!!' if bad else 'ok'} {el.name:8s} frames {el.f0}-{el.f1}, {len(rows)} tested: WHITE on {len(hw)} "
              f"(max {ww['white']} px at {ww['f']}), PRINT on {len(hp)} (max {wp['print']} px at {wp['f']}), "
              f"detail up to {max(r['detail'] for r in rows)} %", flush=True)
        rec = dict(name=el.name, f0=el.f0, f1=el.f1, tested=len(rows), flagged=bad,
                   white_frames=[r["f"] for r in hw], print_frames=[r["f"] for r in hp],
                   worst_white=dict(frame=ww["f"], px=ww["white"]), worst_print=dict(frame=wp["f"], px=wp["print"]),
                   detail_max=max(r["detail"] for r in rows),
                   rows=[{k: v for k, v in r.items() if k not in ("bg", "box")} for r in rows])
        if (bad and scan_all) or el.name in scan_these:
            clear, n_in = scan(el, rows)
            rec["clear_offsets"] = clear[:40]
            near = [f"dy {c['dy']:+d}" + (f" dx {c['dx']:+d}" if c["dx"] else "") +
                    ("" if c["safe"] else " [outside the Shorts safe area]") for c in clear[:8]]
            print(f"     scan {el.name}: {len(clear)} clear offsets of {n_in} inside the frame; nearest: "
                  f"{near or 'none'}", flush=True)
        report.append(rec)
        # the sheet row: the first, middle and last frames where the graphic is (nearly) whole, and the worst
        # frames, all cropped to the same box (the union of its footprints), so the tiles line up
        big = [r for r in rows if r["area"] >= 0.5 * max(q["area"] for q in rows)] or rows
        picks = {big[0]["f"]: "", big[len(big) // 2]["f"]: "", big[-1]["f"]: ""}
        if hw:
            picks[ww["f"]] = " WHITE"
        if hp:
            picks[wp["f"]] = picks.get(wp["f"], "") + " PRINT"
        byf = {r["f"]: r for r in rows}
        box = (min(r["box"][0] for r in rows), max(r["box"][1] for r in rows),
               min(r["box"][2] for r in rows), max(r["box"][3] for r in rows))
        tiles = [tile(el, byf[f], f"{el.name} {f}{tag}", box) for f, tag in sorted(picks.items())]
        th = max(t.shape[0] for t in tiles)
        tiles = [np.concatenate([t, np.zeros((th - t.shape[0], t.shape[1], 3), np.float32)], 0)
                 if t.shape[0] < th else t for t in tiles]
        sep = np.full((th, 6, 3), 255.0, np.float32)
        sheet_rows.append(np.concatenate([x for t in tiles for x in (t, sep)][:-1], axis=1))
    json.dump(dict(elements=report, flagged=n_flag, film_size=film, white_level=WHITE_LV, white_px=WHITE_N,
                   print_px=PRINT_N), open(os.path.join(OUT, "gfx_band.json"), "w"), indent=1)
    per = int(opts.get("per", 8))
    for s in range(0, len(sheet_rows), per):
        chunk = sheet_rows[s:s + per]
        wmax = max(r.shape[1] for r in chunk)
        parts = []
        for r in chunk:
            if r.shape[1] < wmax:
                r = np.concatenate([r, np.zeros((r.shape[0], wmax - r.shape[1], 3), np.float32)], axis=1)
            parts += [r, np.full((12, wmax, 3), (200.0, 30.0, 30.0), np.float32)]
        name = os.path.join(OUT, f"gfxband_{s // per + 1:02d}.jpg")
        save_jpg(np.concatenate(parts[:-1], axis=0), name, width=min(2160, wmax))
        print(name)
    print(f"gfx_band_check: {len(report)} element(s), {n_flag} flagged (!!); {os.path.join(OUT, 'gfx_band.json')}")


main()
