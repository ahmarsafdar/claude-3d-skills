"""Frame-by-frame camera check for a Blender scene's shots. Run it on the original scene to measure what to fix,
and on the new scene before every long render.

    blender -b scene.blend --factory-startup -P check_cameras.py -- [out.json] [options] [SHOT ...]

Options:
  --head Eye.L,Eye.R     objects whose average position is the face (what HEAD-OUT, HEADROOM, CAPTION measure)
  --head-bone Rig:head   or a bone's head position
  --hero Hero,Suit       name prefixes of the subject's own parts, never counted as blocking the view. The face's
                         parent hierarchy and meshes deformed by its armature count automatically.
  --caption 0.68-0.82    the caption band, as fractions of the frame height from the top; "none" to skip.
                         Default 0.68-0.82 for portrait frames, none for landscape.
  --headroom 0.12        eyes closer than this to the frame top are flagged
Without --head/--head-bone the face is each camera's ".subj" empty (camrig cameras), else its focus object, else
the face checks are skipped. Shots are the timeline markers bound to cameras; with none, the whole frame range
with the scene camera.

Prints one line per shot with its flags and writes the numbers to out.json (for the shot report):
  SUBJ-OUT n   the framed subject left the frame on n frames (outside whip frames)
  HEAD-OUT n   the face left the frame on n frames (not flagged for inserts)
  CAPTION n    the face sat behind the captions on n frames
  HEADROOM n   the eyes were within the headroom limit of the frame top on n frames
  PAN x        the view turned faster than 3.5 deg a frame (a jolt)
  JERK x       the turn rate changed by more than 0.9 deg a frame in one frame
  BUMP x       the camera position jumped (acceleration above 3 % of the subject distance a frame)
  ROLL x (fF)  the picture turned about its own centre faster than 6 deg in one frame (worst x, on frame F): a
               camera looking (nearly) straight down or up whose TRACK_TO up flipped as the subject passed under
               it. Soyuz R07 (2026-11-20) spun 180 degrees over f1444-1448, which only the final frames showed.
               A pan alone turns the picture by the pan times the sine of the tilt (2.5 deg a frame for a 3.5-degree
               pan looking 45 degrees down). camrig holds the up of such shots (S(up=...)); this catches the rest.
  BLOCKED obj  something opaque sat between the camera and the face (checked every 3rd frame)
  INSIDE obj   the camera sat inside an object (its view starts on a back face)
PAN, JERK, BUMP and ROLL limits are for 30 fps and scale with the frame rate. Whip frames are left out of the motion
and framing counts (camrig marks them on the camera).
"""
import bpy, sys, json, math
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts, only, out_json = {}, [], None
i = 0
while i < len(argv):
    a = argv[i]
    if a.startswith("--"):
        opts[a[2:]] = argv[i + 1]
        i += 2
        continue
    if a.endswith(".json"):
        out_json = a
    else:
        only.append(a)
    i += 1

sc = bpy.context.scene
FPS = sc.render.fps / sc.render.fps_base
SCALE = 30.0 / FPS                     # limits are per frame at 30 fps
PAN_MAX, JERK_MAX, BUMP_MAX = 3.5 * SCALE, 0.9 * SCALE ** 2, 0.03 * SCALE ** 2
ROLL_MAX = 6.0 * SCALE
aspect = (sc.render.resolution_x * sc.render.pixel_aspect_x) / (sc.render.resolution_y * sc.render.pixel_aspect_y)
cap = opts.get("caption", "0.68-0.82" if aspect < 1 else "none")
CAPTION = None if cap == "none" else tuple(float(x) for x in cap.split("-"))
HEADROOM = float(opts.get("headroom", 0.12))
HERO_PREFIX = tuple(p for p in opts.get("hero", "").split(",") if p)

head_objs = [bpy.data.objects[n] for n in opts["head"].split(",")] if "head" in opts else []
head_bone = None
if "head-bone" in opts:
    rn, bn = opts["head-bone"].split(":")
    head_bone = (bpy.data.objects[rn], bn)


def top(o):
    while o.parent is not None:
        o = o.parent
    return o


HERO_TOPS = {top(o) for o in head_objs} | ({top(head_bone[0])} if head_bone else set())


def is_hero(o):
    if top(o) in HERO_TOPS:
        return True
    for m in getattr(o, "modifiers", []):
        if m.type == "ARMATURE" and m.object is not None and top(m.object) in HERO_TOPS:
            return True
    return bool(HERO_PREFIX) and o.name.startswith(HERO_PREFIX)


def visible(o):
    if o.hide_render or not getattr(o, "visible_camera", True):
        return False
    v = o.get("vis")                   # a custom fade property, if the scene uses one
    return v is None or v > 0.05


def face_point(cam):
    if head_objs:
        return sum((o.matrix_world.translation for o in head_objs), Vector()) / len(head_objs)
    if head_bone:
        rig, bn = head_bone
        return rig.matrix_world @ rig.pose.bones[bn].head
    s = bpy.data.objects.get(cam.name + ".subj")
    if s is not None:
        return s.matrix_world.translation.copy()
    fo = cam.data.dof.focus_object if cam.data.dof.use_dof else None
    return fo.matrix_world.translation.copy() if fo is not None else None


def blocker(cam_p, head):
    dg = bpy.context.evaluated_depsgraph_get()
    d = head - cam_p
    dist = d.length - 0.35
    if dist <= 0.05:
        return None
    dirv = d.normalized()
    o = cam_p.copy()
    left = dist
    for _ in range(10):
        hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, o, dirv, distance=left)
        if not hit:
            return None
        src = ob.original if hasattr(ob, "original") else ob
        if not is_hero(src) and visible(src) and not src.name.startswith(("Fill", "Rim")):
            return src.name
        step = (loc - o).length + 1e-3
        o = loc + dirv * 1e-3
        left -= step
        if left <= 0:
            return None
    return None


def inside(cam_p, fwd):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, cam_p, fwd, distance=1e5)
    if hit and nrm.dot(fwd) > 0.2:
        src = ob.original if hasattr(ob, "original") else ob
        if visible(src) and not is_hero(src):
            return src.name
    return None


def twist(D0, U0, D1, U1):
    """Degrees the picture turns about its centre between two frames: U1 against U0 carried along by the smallest
    turn of the view from D0 to D1 (the same measure as camrig.twist)."""
    Ut = D0.rotation_difference(D1) @ U0
    return math.degrees(math.atan2(D1.dot(Ut.cross(U1)), Ut.dot(U1)))


def frame_tan(cam):
    """2 x tan(half the vertical view angle): the frame's height at 1 m (sensor fit and aspect included)."""
    vf = cam.data.view_frame(scene=sc)
    ys = [v.y for v in vf]
    return (max(ys) - min(ys)) / max(abs(vf[0].z), 1e-6)


ms = sorted([m for m in sc.timeline_markers if m.camera], key=lambda m: m.frame)
shots = [(m.name, m.camera, m.frame, (ms[k + 1].frame - 1) if k + 1 < len(ms) else sc.frame_end) for k, m in enumerate(ms)]
if not shots:
    shots = [("SHOT", sc.camera, sc.frame_start, sc.frame_end)]
report = []
for name, cam, f0, f1 in shots:
    if only and name not in only:
        continue
    whip_in = bool(cam.get("whip_in", False))
    whip_out = bool(cam.get("whip_out", False))
    insert = bool(cam.get("insert", False))
    subj = bpy.data.objects.get(cam.name + ".subj")
    rows = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        mw = cam.matrix_world
        cp = mw.translation.copy()
        fwd = (mw.to_3x3() @ Vector((0, 0, -1))).normalized()
        upv = (mw.to_3x3() @ Vector((0, 1, 0))).normalized()
        head = face_point(cam)
        sp = subj.matrix_world.translation.copy() if subj else head
        row = dict(f=f, cp=cp, fwd=fwd, up=upv, lens=cam.data.lens, ft=frame_tan(cam))
        if head is not None:
            ph = world_to_camera_view(sc, cam, head)
            row["ph"] = (ph.x, 1 - ph.y, ph.z)
        if sp is not None:
            ps = world_to_camera_view(sc, cam, sp)
            row["ps"] = (ps.x, 1 - ps.y, ps.z)
            row["d"] = (sp - cp).length
        else:
            row["d"] = 5.0
        if (f - f0) % 3 == 0:
            row["blk"] = blocker(cp, head) if head is not None else None
            row["in"] = inside(cp, fwd)
        rows.append(row)
    n = len(rows)
    skip = set()
    if whip_in:
        skip |= set(range(0, min(n, round(0.23 * FPS))))
    if whip_out:
        skip |= set(range(max(0, n - round(0.17 * FPS)), n))
    omega = [0.0] + [math.degrees(rows[j]["fwd"].angle(rows[j - 1]["fwd"], 0.0)) for j in range(1, n)]
    jerk = [0.0, 0.0] + [abs(omega[j] - omega[j - 1]) for j in range(2, n)]
    vel = [Vector()] + [rows[j]["cp"] - rows[j - 1]["cp"] for j in range(1, n)]
    acc = [0.0, 0.0] + [(vel[j] - vel[j - 1]).length / max(rows[j]["d"], 0.3) for j in range(2, n)]
    roll = [0.0] + [abs(twist(rows[j - 1]["fwd"], rows[j - 1]["up"], rows[j]["fwd"], rows[j]["up"]))
                    for j in range(1, n)]
    okf = [j for j in range(n) if j not in skip]
    max_om = max((omega[j] for j in okf), default=0.0)
    roll_j = max((j for j in okf if j >= 1), key=lambda j: roll[j], default=0)
    max_roll = roll[roll_j] if n > 1 else 0.0
    max_jk = max((jerk[j] for j in okf if j >= 2), default=0.0)
    max_ac = max((acc[j] for j in okf if j >= 2), default=0.0)
    inframe = lambda p, mx, my: p[2] > 0 and mx <= p[0] <= 1 - mx and my <= p[1] <= 1 - my
    framed = [r for j, r in enumerate(rows) if j not in skip]
    has_face = all("ph" in r for r in rows)
    subj_out = sum(1 for r in framed if "ps" in r and not inframe(r["ps"], 0.02, 0.02))
    head_out = sum(1 for r in framed if has_face and not inframe(r["ph"], 0.04, 0.05))
    caption = sum(1 for r in rows if has_face and CAPTION and r["ph"][2] > 0 and CAPTION[0] <= r["ph"][1] <= CAPTION[1]
                  and 0.1 <= r["ph"][0] <= 0.9)
    headroom = sum(1 for r in rows if has_face and r["ph"][2] > 0 and 0.0 <= r["ph"][1] < HEADROOM and 0 <= r["ph"][0] <= 1)
    blocked = sorted({r["blk"] for r in rows if r.get("blk")})
    insides = sorted({r["in"] for r in rows if r.get("in")})
    flags = []
    if subj_out and subj is not None:
        flags.append(f"SUBJ-OUT {subj_out}")
    if head_out and not insert:
        flags.append(f"HEAD-OUT {head_out}")
    if caption and not insert:
        flags.append(f"CAPTION {caption}")
    if headroom and not insert:
        flags.append(f"HEADROOM {headroom}")
    if max_om > PAN_MAX:
        flags.append(f"PAN {max_om:.1f}")
    if max_jk > JERK_MAX:
        flags.append(f"JERK {max_jk:.2f}")
    if max_ac > BUMP_MAX:
        flags.append(f"BUMP {max_ac:.3f}")
    if max_roll > ROLL_MAX:
        flags.append(f"ROLL {max_roll:.1f} (f{rows[roll_j]['f']})")
    if blocked and not insert:
        flags.append("BLOCKED " + ",".join(blocked))
    if insides:
        flags.append("INSIDE " + ",".join(insides))
    med = lambda v: sorted(v)[len(v) // 2] if v else -1.0
    hx = [r["ph"][0] for r in rows if "ph" in r and r["ph"][2] > 0]
    hy = [r["ph"][1] for r in rows if "ph" in r and r["ph"][2] > 0]
    hmx = med([r["ph"][0] for r in framed if "ph" in r and r["ph"][2] > 0])
    hmy = med([r["ph"][1] for r in framed if "ph" in r and r["ph"][2] > 0])
    ds = [r["d"] for r in rows]
    frame_h = med([r["d"] * r["ft"] for r in framed]) if framed else -1.0
    travel = sum(v.length for v in vel)
    turn = sum(omega[j] for j in okf)
    lens = (rows[0]["lens"], rows[-1]["lens"])
    line = (f"{'!!' if flags else '  '} {name:6s} {n:4d}f {cam.name:12s} lens {lens[0]:.0f}->{lens[1]:.0f} "
            f"d {min(ds):.2f}-{max(ds):.2f} frame-h {frame_h:.2f}m"
            + (f" face x {min(hx, default=-1):.2f}-{max(hx, default=-1):.2f} y {min(hy, default=-1):.2f}-{max(hy, default=-1):.2f}" if has_face else " (no face point)")
            + f" travel {travel:.2f}m turn {turn:.0f}deg pan<= {max_om:.2f} jerk<= {max_jk:.2f} roll<= {max_roll:.2f}"
            + ("  " + " | ".join(flags) if flags else ""))
    print(line)
    report.append(dict(name=name, camera=cam.name, frames=n, lens=lens, dmin=min(ds), dmax=max(ds), frame_h=frame_h,
                       head_x=[min(hx, default=-1), max(hx, default=-1)], head_y=[min(hy, default=-1), max(hy, default=-1)],
                       head_med=[hmx, hmy], head_out=head_out, travel=travel, turn=turn, max_pan=max_om,
                       max_jerk=max_jk, max_bump=max_ac, max_roll=max_roll, flags=flags,
                       dof=bool(cam.data.dof.use_dof), fstop=cam.data.dof.aperture_fstop if cam.data.dof.use_dof else None,
                       insert=insert, whip_in=whip_in))
if out_json:
    json.dump(report, open(bpy.path.abspath(out_json), "w"), indent=1)
    print("wrote", out_json)
