"""Which burned-in captions cover the hero's face: each caption's real text box (from its PNG's alpha) against the
face projected through the shot camera, on every frame the caption is on screen. Run it whenever captions are made
or changed, before the finish. check_cameras.py's caption band only tests one face point against a fixed band; this
tests the whole face against each caption's own box, wherever the caption sits.

    blender -b scene.blend --factory-startup -P caption_face_check.py -- captions.json 'renders/captions/cap_####.png' \\
        out.json --eyes Eye.L,Eye.R --chin HeroRig:jaw [--brows Brow.L,Brow.R] [--hero Hero] [--step 1]

captions.json  a list of {"text", "f0", "f1"} (scene frames, f1 exclusive) or {"text", "start", "end"} (seconds from
               the scene's first frame), in the order of their PNGs
PNGS           the caption PNGs, full frame with a transparent background: a pattern with #### (or %04d) for the
               caption's 1-based number, or a folder of PNGs taken in name order. A caption's box is where its alpha
               is over 40 of 255, measured at quarter size.
--eyes A,B     the two eyes: objects (their origins) or Rig:bone (the bones' heads)
--chin X       the chin: Rig:bone (the bone's tail) or an object (its origin). An MPFB rig's jaw bone tail sits
               within about 0.03 of the visible chin.
--brows A,B    the brows: objects (their bounding-box centres, because separate brow meshes built on the head bone
               have their origins far off, at the bone) or Rig:bone (the bones' heads). Without them the brow line
               is put a third of the eyes-to-chin distance above the eyes.
--hero A,...   objects that are hidden for render where the hero is out of the shot: those frames are skipped
--step N       check every Nth frame (default 1). The deep-sea film (4,182 frames) took 17 min on a busy Mac;
               --step 2 halves that, and can miss a 1-frame touch.
--boxes P      also write the measured caption boxes to P ([x0, y0, x1, y1] from the top left, fractions)

The face runs across the eyes, widened by 0.7 of their spacing on each side, and from above the brows to the chin.
Each overlapping frame is scored by the first zone the caption box crosses:
  EYES   brows to just under the eyes: move that caption
  MOUTH  40-85 % of the way from the eyes to the chin, an approximate band: look at the frames. On the deep-sea H03
         close-up three MOUTH-scored captions sat on the chin under the snorkel, mouth clear, and stayed.
  EDGE   only the forehead or the chin (on a full-frame close-up there may be no face-free spot)
Frames where the eyes are behind the camera or off screen are skipped. A face hidden behind something (seen from
outside a vehicle) can still be flagged, so look at every flagged caption in the frames before moving it.
Prints a CAPFACE line per caption that touches the face, and writes out.json: per such caption its number, text,
f0, f1, worst zone, frames per zone, and the first and last frame of the worst zone.

The fix is to move that one caption, not re-render the film: give it its own height in the caption script (the
deep-sea film's PLACE = {"a giant gas tank": 0.83} put it at the top, by the lamp the hero stares at), with a heavier
outline and shadow where the background is bright, re-render that caption's PNG, and run this again.
"""
import bpy, json, os, re, shutil, struct, subprocess, sys
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts, pos = {}, []
i = 0
while i < len(argv):
    if argv[i].startswith("--"):
        opts[argv[i][2:]] = argv[i + 1]
        i += 2
    else:
        pos.append(argv[i])
        i += 1
if len(pos) != 3 or "eyes" not in opts or "chin" not in opts:
    sys.exit("caption_face_check.py -- captions.json PNGS out.json --eyes A,B --chin Rig:bone [--brows A,B] [--hero X]")
CAPS_JSON, PNGS, OUT_JSON = (bpy.path.abspath(p) for p in pos)
STEP = int(opts.get("step", 1))
sc = bpy.context.scene
ob = bpy.data.objects
FPS = sc.render.fps / sc.render.fps_base


def need(name):
    if name not in ob:
        sys.exit(f"caption_face_check.py: no object named {name!r} in this scene")
    return ob[name]


def point(spec, bbox=False, tail=False):
    """A world-space point getter: 'Object' (origin, or bounding-box centre) or 'Rig:bone' (head, or tail)."""
    if ":" in spec:
        rn, bn = spec.split(":", 1)
        rig = need(rn)
        if bn not in rig.pose.bones:
            sys.exit(f"caption_face_check.py: {rn} has no bone {bn!r}")
        return lambda: rig.matrix_world @ (rig.pose.bones[bn].tail if tail else rig.pose.bones[bn].head)
    o = need(spec)
    if bbox:
        return lambda: o.matrix_world @ (sum((Vector(b) for b in o.bound_box), Vector()) / 8)
    return lambda: o.matrix_world.translation.copy()


eyes = [point(s) for s in opts["eyes"].split(",")]
brows = [point(s, bbox=True) for s in opts["brows"].split(",")] if opts.get("brows") else []
chin = point(opts["chin"], tail=True)
heroes = [need(n) for n in opts.get("hero", "").split(",") if n]
if len(eyes) != 2:
    sys.exit("caption_face_check.py: --eyes takes two names")

# ---- the captions and their boxes
caps = json.load(open(CAPS_JSON))
for c in caps:
    if "f0" not in c:
        c["f0"] = sc.frame_start + int(round(c["start"] * FPS))
        c["f1"] = sc.frame_start + int(round(c["end"] * FPS))
if os.path.isdir(PNGS):
    pngs = [os.path.join(PNGS, n) for n in sorted(os.listdir(PNGS)) if n.lower().endswith(".png")]
else:
    pat = re.sub(r"#+", lambda m: f"%0{len(m.group(0))}d", PNGS)
    pngs = [pat % (k + 1) for k in range(len(caps))]
if len(pngs) < len(caps) or not all(os.path.exists(p) for p in pngs[:len(caps)]):
    sys.exit(f"caption_face_check.py: {len(caps)} captions but the PNGs are missing or fewer ({PNGS})")
FFMPEG = shutil.which("ffmpeg") or next((p for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg")
                                         if os.path.exists(p)), "ffmpeg")


def alpha_box(path):
    """[x0, y0, x1, y1] of the caption's letters, fractions of the frame from the top left (alpha > 40 at 1/4 size)."""
    import numpy as np
    with open(path, "rb") as fh:
        w, h = struct.unpack(">II", fh.read(24)[16:24])            # the PNG's IHDR
    W, H = max(1, w // 4), max(1, h // 4)
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-vf", f"alphaextract,scale={W}:{H}:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(H, W)
    ys, xs = np.nonzero(a > 40)
    if not len(xs):
        return None
    return [round(xs.min() / W, 4), round(ys.min() / H, 4), round((xs.max() + 1) / W, 4), round((ys.max() + 1) / H, 4)]


boxes = [alpha_box(p) for p in pngs[:len(caps)]]
if opts.get("boxes"):
    json.dump(boxes, open(bpy.path.abspath(opts["boxes"]), "w"))
print(f"CAPFACE {len(caps)} captions; boxes from {len(boxes)} PNGs, y {min(b[1] for b in boxes if b):.3f}-"
      f"{max(b[3] for b in boxes if b):.3f} of the height from the top", flush=True)

markers = sorted([m for m in sc.timeline_markers if m.camera], key=lambda m: m.frame)


def view(cam, co):
    p = world_to_camera_view(sc, cam, co)
    return p.x, 1.0 - p.y, p.z


out = []
for i, c in enumerate(caps):
    if boxes[i] is None:
        print(f"CAPFACE {i + 1:3d} '{c['text']}': its PNG is empty, skipped", flush=True)
        continue
    hits = []
    bx0, by0, bx1, by1 = boxes[i]
    for f in range(c["f0"], c["f1"], STEP):
        sc.frame_set(f)
        under = [m for m in markers if m.frame <= f]
        cam = max(under, key=lambda m: m.frame).camera if under else sc.camera
        if cam is None or any(h.hide_render for h in heroes):
            continue
        e = [view(cam, g()) for g in eyes]
        if any(p[2] <= 0 for p in e) or not all(-0.1 <= p[0] <= 1.1 and -0.1 <= p[1] <= 1.1 for p in e):
            continue
        ey = (e[0][1] + e[1][1]) / 2
        cy = view(cam, chin())[1]
        if brows:
            b = [view(cam, g()) for g in brows]
            by = (b[0][1] + b[1][1]) / 2
        else:
            by = ey - (cy - ey) / 3
        span = abs(e[0][0] - e[1][0])
        fh = abs(cy - by)
        zones = {"EYES": (by - 0.06 * fh, ey + 0.1 * fh), "MOUTH": (ey + 0.4 * (cy - ey), ey + 0.85 * (cy - ey)),
                 "EDGE": (by - 0.35 * fh, cy)}
        x0, x1 = min(p[0] for p in e) - 0.7 * span, max(p[0] for p in e) + 0.7 * span
        if min(x1, bx1) - max(x0, bx0) <= 0:
            continue
        for z, (a, b_) in zones.items():
            lo, hi = min(a, b_), max(a, b_)
            if min(hi, by1) - max(lo, by0) > 0:
                hits.append((f, z))
                break
    if hits:
        cnt = {z: sum(1 for _, q in hits if q == z) for z in ("EYES", "MOUTH", "EDGE")}
        worst = "EYES" if cnt["EYES"] else "MOUTH" if cnt["MOUTH"] else "EDGE"
        fr = [f for f, q in hits if q == worst]
        out.append(dict(cap=i + 1, text=c["text"], f0=c["f0"], f1=c["f1"], zone=worst, counts=cnt,
                        first=fr[0], last=fr[-1]))
        print(f"CAPFACE {i + 1:3d} {worst:5s} '{c['text']}' f{c['f0']}-{c['f1'] - 1}: {cnt} "
              f"({worst} {fr[0]}..{fr[-1]})", flush=True)
json.dump(out, open(OUT_JSON, "w"), indent=1)
n_bad = sum(1 for o in out if o["zone"] != "EDGE")
print(f"CAPFACE done: {len(out)} captions touch the face, {n_bad} on the eyes or mouth -> {OUT_JSON}", flush=True)
