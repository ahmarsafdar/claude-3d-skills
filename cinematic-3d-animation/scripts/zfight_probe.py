"""Finds where a shot can z-fight, before (or without) rendering: two surfaces so close together, one behind the other
along the camera's line of sight, that the depth buffer can't tell them apart at that distance.

    blender -b scenes/X.blend --factory-startup -P zfight_probe.py [-- E55,E56] [--grid 27x48] [--frames 5]
        [--plan plan/shots.json] [--out out/checks/zfight_X.json]

Why (2026-11-19, the electric airliner's final frames): E55's map z-fought. The cameras clipped from 0.02 m to 250 km
(camrig's defaults); at E55's 1,450 m the depth buffer resolves only metres, and the sea sat 0.2 m under the land, so
whole land triangles lost to the sea in straight-edged slabs. Nothing before the render looked at this.

How: for each shot (each camera marker), on --frames frames spread over the shot, a grid of rays through the lens.
Each ray's first hit on a surface that renders at that frame, then the next surface behind it along the same ray.
The depth step a 24-bit buffer resolves at distance d is about d^2 / (clip_start x 2^24) (perspective depth; EEVEE's
float depth is no better near the far end). A pair is LIKELY to fight when the gap between the two surfaces is under
one such step, a RISK under 4 (the hidden surface can win on some pixels and frames: the shimmer or slabs of a
z-fight). Measured on the airliner's map: E55 before the fix, the sea 20 cm under the land at 860 m, a step of 2.2 m:
slabs on a third of the frames; E51, labels 10 cm over the land at 183 m, a step of 10 cm: rendered clean.
Ignored: surfaces that don't render at the frame (hide_render, keyed), one object's own front and back in the same
material or closer than --min-gap (a closed mesh's own back face: a plane's thickness, a ring's band), and pairs whose front surface is transparent
(a blended material: the one behind shows through anyway). A RISK is only a risk: look at the frames there (a
transparent overlay can sit on purpose close over a surface), then raise the camera's clip_start (S(..., clip_start=)),
or move the layers apart.
Read-only. Prints one line per shot; RISK lines name the frame, the screen point (x, y from the top-left), the two
objects, the distance, the gap and the resolvable step.
"""
import bpy, json, math, os, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(name, default):
    return argv[argv.index(name) + 1] if name in argv else default


ONLY = set(a for a in argv[0].split(",")) if argv and not argv[0].startswith("--") else None
GX, GY = (int(v) for v in opt("--grid", "27x48").split("x"))
NF = int(opt("--frames", "5"))
MIN_GAP = float(opt("--min-gap", "0.0005"))
OUT = opt("--out", "")
SAFETY = 4.0

sc = bpy.context.scene
markers = sorted([m for m in sc.timeline_markers if m.camera], key=lambda m: m.frame)
ends = {}
for i, m in enumerate(markers):
    ends[m.name] = (markers[i + 1].frame - 1) if i + 1 < len(markers) else sc.frame_end
# a shots.json (a list of {"id", "t0" seconds}), when there is one, gives the real shot ends (a scene file's markers
# skip other files' shots): --plan, else the project's plan/shots.json next to the scenes folder. Its seconds turn
# into frames at the scene's own rate, counted from frame_start, the way camrig places the markers. (Until 2026-12-06
# this read them at 30 fps: on a 25 fps film each shot was sampled up to a fifth past its end, on the next shot's
# frames, and a real RISK on a shot's last frame came back "ok".) A row with no t0 leaves the markers' end.
plan = opt("--plan", bpy.path.abspath("//../plan/shots.json"))
FPS = sc.render.fps / sc.render.fps_base
if os.path.exists(plan):
    P = json.load(open(plan))
    P = P.get("shots", P) if isinstance(P, dict) else P
    for i, s in enumerate(P):
        sid = s.get("id") or s.get("shot") or s.get("name")     # (2026-11-20: Haramain's plan names shots "name")
        if sid not in ends:
            continue
        if i + 1 == len(P):
            ends[sid] = sc.frame_end
        elif P[i + 1].get("t0") is not None:
            ends[sid] = sc.frame_start + round(P[i + 1]["t0"] * FPS) - 1


def transparent(ob, poly_index):
    try:
        slot = ob.material_slots[ob.data.polygons[poly_index].material_index] if ob.type == "MESH" else None
        mat = slot.material if slot else None
    except (IndexError, AttributeError):
        mat = None
    if mat is None:
        return False
    return getattr(mat, "surface_render_method", "DITHERED") == "BLENDED" or getattr(mat, "blend_method", "OPAQUE") in ("BLEND",)


_PARENT = {}
def _walk(c):
    for ch in c.children:
        _PARENT[ch.name] = c
        _walk(ch)
_walk(sc.collection)


def _coll_renders(c):
    while c is not None:
        if c.hide_render:
            return False
        c = _PARENT.get(c.name)
    return True


def renders(ob):
    """False when the object or a parent is hidden from render, or when every collection it is in (or one above that)
    is: boolean cutters live in a render-hidden collection, and the ant film's nest cutters read as LIKELY glass/nest
    z-fights in eight shots until this looked at collections too (2026-11-21)."""
    o = ob
    while o is not None:
        if o.hide_render:
            return False
        o = o.parent
    cols = ob.users_collection
    return not cols or any(_coll_renders(c) for c in cols)


report = []
for m in markers:
    if ONLY and m.name not in ONLY:
        continue
    cam = m.camera
    f0, f1 = m.frame, ends[m.name]
    frames = sorted(set(round(f0 + (f1 - f0) * k / max(NF - 1, 1)) for k in range(NF)))
    risks, worst = [], None
    samples = 0
    for f in frames:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        cs = cam.data.clip_start
        mw = cam.matrix_world
        o = mw.translation
        fr = [mw @ v for v in cam.data.view_frame(scene=sc)]       # top-right, bottom-right, bottom-left, top-left
        for a in range(GX):
            for b in range(GY):
                u, v = (a + 0.5) / GX, (b + 0.5) / GY
                p = fr[3].lerp(fr[0], u).lerp(fr[2].lerp(fr[1], u), v)
                d = (p - o).normalized()
                start, travelled, first = o.copy(), 0.0, None
                for _ in range(12):                                 # past surfaces that don't render
                    hit, loc, nor, idx, ob, _mx = sc.ray_cast(dg, start, d)
                    if not hit:
                        break
                    travelled += (loc - start).length
                    src = ob.original if hasattr(ob, "original") else ob
                    if renders(src):
                        if first is None:
                            if travelled < cs:
                                start = loc + d * 1e-4; travelled += 1e-4
                                continue
                            first = (travelled, src, idx, nor.copy())
                        else:
                            gap = travelled - first[0]
                            mi = lambda o_, i_: (o_.data.polygons[i_].material_index if o_.type == "MESH" and i_ < len(o_.data.polygons) else -1)
                            if src == first[1] and (gap < MIN_GAP or mi(src, idx) == mi(first[1], first[2])):
                                break                               # one surface's own two sides: one colour, no fight
                            if True:
                                res = first[0] ** 2 / (cs * 2 ** 24)
                                samples += 1
                                if gap < SAFETY * res and not transparent(first[1], first[2]) and gap > 0:
                                    r = dict(frame=f, x=round(u, 2), y=round(v, 2), front=first[1].name, behind=src.name,
                                             likely=gap < res,
                                             dist=round(first[0], 2), gap_cm=round(gap * 100, 3), step_cm=round(res * 100, 3),
                                             ratio=round(res / gap, 2))
                                    risks.append(r)
                                    if worst is None or r["ratio"] > worst["ratio"]:
                                        worst = r
                                break
                    start = loc + d * max(1e-4, travelled * 1e-6)
                    travelled += max(1e-4, travelled * 1e-6)
    pairs = sorted(set((r["front"], r["behind"]) for r in risks))
    likely = sum(1 for r in risks if r["likely"])
    line = (f"ZF {m.name} {cam.name} clip {cam.data.clip_start:g}: {len(risks)} risky ({likely} likely: gap under one "
            f"step) of {samples} layered samples")
    if worst:
        line += (f"; worst f{worst['frame']} at ({worst['x']}, {worst['y']}): {worst['front']} over {worst['behind']}, "
                 f"{worst['dist']} m away, gap {worst['gap_cm']} cm vs step {worst['step_cm']} cm; pairs: "
                 + "; ".join(f"{a} / {b}" for a, b in pairs[:6]))
    print(("LIKELY " if likely else "RISK   " if risks else "ok     ") + line, flush=True)
    report.append(dict(shot=m.name, camera=cam.name, clip_start=cam.data.clip_start, risky=len(risks), layered=samples,
                       worst=worst, pairs=pairs, risks=risks[:200]))
if OUT:
    os.makedirs(os.path.dirname(bpy.path.abspath("//../" + OUT)) if not os.path.isabs(OUT) else os.path.dirname(OUT), exist_ok=True)
    json.dump(report, open(OUT if os.path.isabs(OUT) else bpy.path.abspath("//../" + OUT), "w"), indent=1)
print("ZF DONE", len(report), "shots")
