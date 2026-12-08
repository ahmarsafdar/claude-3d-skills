"""Checks that everything that moves in a Blender scene moves smoothly, before the render: every deforming bone of
every rig and every animated object, followed on screen through the shot cameras, frame by frame (no motion blur).
Run it before showing the animation to the user and before every long render, next to check_cameras.py (which
checks the cameras themselves).

    blender -b scene.blend --factory-startup -P motion_check.py -- [out.json] [--min-px 12] [--ratio 4]
                                                                   [--smear-px 4.8] [--face head]
                                                                   [--frames 1-300] [SHOT ...]

What it follows:
  - each rig (an armature that deforms a mesh): its deform bones' head, tail, and a point off the bone's side, so a
    twist shows (a forearm rolling 180 degrees barely moves its head and tail);
  - each other mesh, curve or text object that is animated, constrained, or parented to something animated or to a
    bone: its origin and a corner of its bounding box.
A step is a point's own move in the world between two frames, in pixels at its distance from the shot camera: what
the move looks like on screen, whatever the camera does. A camera tracking the hero would hide his stutter in
on-screen positions; the camera's own moves are check_cameras.py's job. A point counts on a frame only where it
renders (hide_render off, seen by the camera, a "vis" fade property over 0.05) and sits in front of the camera,
within the frame or near it.

Flags, per shot (steps between a shot's own frames: the cut itself is never one, but a key landing a frame after it
is):
  POP     a point jumps: a step of --min-px or more (default 0.6 % of the frame's long side: 12 px at 1920) and
          --ratio times the median of its steps around it, 5 frames each side, +1 px. One or two frames running: a
          key a frame off, an IK flip, a constraint switching, a prop snapping to a new parent. TWIST when only a
          bone's side point jumps (it rolled). ALL when most of what moves jumps on the same frame: a root or parent
          jumping, or the whole action keyed a frame off. FAST when it runs 3 or more frames: fast action, or not.
  HOLD    a point moving 0.4 % of the long side a frame (8 px) stops dead for 1-2 frames, then goes on the same way:
          a stutter (a duplicated key, a hold keyed by mistake).
  JITTER  a point reverses direction on 3 or more steps in a row, each 3 px or more: shaking. Can be deliberate
          (a shiver, chattering teeth) only while it doesn't SMEAR.
  SMEAR   a point shaking back and forth (2 or more reversals in 4 steps) so fast that the shutter draws a streak
          of --smear-px or more (the shutter fraction times its step: default 0.25 % of the long side, 4.8 px at
          1920): it renders as a blur or a ghost, not as motion. One flag per spell, split ON THE FACE (the head
          bone, everything under it and anything riding those bones: --face names the head bone when it isn't
          called head, Head or spine.006) and on the body. On a face it is never deliberate. The fire film's hook
          (shutter 0.3) showed it: in the H04 close-up a whole-body shiver shook his head so his eyes, lips and
          jaw streaked 15-16 px a frame, and the jaw chattering 3.2 degrees every 0.11 s streaked his lips, jaw
          and tongue 13 px on its own (shiver muted; 2 degrees every 0.2 s was clean): the user saw a smeared
          purple mouth. Before SMEAR this check listed the hook's shaking only as 86 JITTER flags, which these notes
          called deliberate in a shiver.
Each jump is measured twice, in the world and against what the point hangs from (its parent bone, the rig, its parent
object or bone), and flagged on either ("world" or "on its parent" in the output): a backpack snapping 25 cm off a
walking hero moves only 3.6x his walk in the world, but 219x its usual move on his back. On a frame where the parent
is scaled flat or to nothing, the point is measured in the world only.
Whip-in and whip-out frames move hard on purpose and handheld shots shake: their flags are marked, still listed.
Look at each flag in Blender (review_view.py) or a still, find the key behind it with
fix_frames.py diag:F-1,F,F+1, fix it in the scene (or the build script), and run this again until it is clean or
every flag left is deliberate and named in the report.
Writes per shot: points followed, flags with frames and the points behind them (biggest first) to out.json.

Measured: on the skill's test scene it found all four planted faults (an arm twisting 25 degrees in a frame, a
forearm rolled 180 degrees for one frame, a backpack snapping 25 cm, a 2-frame stutter) and nothing on the clean
scene. On the deep-sea film's scene (2 rigs, 167 deform bones, 218 animated objects) frames 1-700 took 42 s and
gave 8 flags, each worth a look: a whip (marked), two stamps swapped by moving them in one frame (deliberate), a
head pose landing one frame after the S02 cut, three frames of fast moves into the S02 cut.
"""
import bpy, sys, json, math, re
from mathutils import Vector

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
W, H = sc.render.resolution_x, sc.render.resolution_y
LONG = max(W, H)
MIN_PX = float(opts.get("min-px", round(0.006 * LONG, 1)))
RATIO = float(opts.get("ratio", 4))
MOVING, JIT = 0.004 * LONG, 0.0015 * LONG
SHUTTER = sc.render.motion_blur_shutter if sc.render.use_motion_blur else 0.0
SMEAR_PX = float(opts.get("smear-px", round(0.0025 * LONG, 1)))
RANGE = tuple(int(x) for x in opts["frames"].split("-")) if "frames" in opts else None
DRAWN = {"MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL", "GPENCIL"}


def flat(m3):
    """A 3x3 frame squashed flat or to nothing (a scale of 0 on some axis): it cannot be inverted, so no move can be
    measured in it. (Until 2026-12-06 it was inverted anyway: a tracer riding a round that is keyed at scale 0 until
    it fires read as a jump of 1,775,444 px "on its parent" on the frame the round appeared.)"""
    big = max(m3.col[i].length for i in range(3))
    return abs(m3.determinant()) <= 1e-9 * big ** 3


def renders(o):
    if o.hide_render or not getattr(o, "visible_camera", True):
        return False
    v = o.get("vis")
    try:
        return v is None or float(v) > 0.05
    except (TypeError, ValueError):
        return True


def animated(o):
    """o or anything it hangs from is keyed, driven or constrained, or it rides a bone."""
    while o is not None:
        ad = o.animation_data
        if (ad and (ad.action or len(ad.drivers))) or len(o.constraints) or o.parent_type == "BONE":
            return True
        o = o.parent
    return False


# ---- what to follow
rigs = {}                                            # armature -> the meshes it deforms
for o in sc.objects:
    for m in getattr(o, "modifiers", []):
        if m.type == "ARMATURE" and m.object is not None and o.type in DRAWN:
            rigs.setdefault(m.object, []).append(o)
deformed = {o for ms in rigs.values() for o in ms}
bones = [(rig, b.name) for rig in rigs for b in rig.data.bones if b.use_deform and b.length > 1e-5]
objs = [o for o in sc.objects if o.type in DRAWN and o not in deformed and animated(o)]

# ---- the face: the head bone (--face NAME[,NAME], else a bone called head, Head, mixamorig:Head or Rigify's
# spine.006) and everything under it (jaw, lips, eyes, brows), plus objects riding those bones (separate eyes)
FACE = {}
for arm in [o for o in sc.objects if o.type == "ARMATURE"]:
    want = [n for n in opts.get("face", "").split(",") if n in arm.data.bones]
    heads = [arm.data.bones[n] for n in want] or [
        b for b in arm.data.bones
        if re.fullmatch(r"(def-|org-)?(head|spine\.006)", b.name.split(":")[-1], re.I)]
    FACE[arm] = {x.name for h in heads for x in [h] + list(h.children_recursive)}


def on_face(o):
    while o is not None:
        par = o.parent
        if par in FACE and o.parent_type == "BONE" and o.parent_bone in FACE[par]:
            return True
        o = par
    return False


FACE_PTS = {f"{arm.name}:{n}" for arm, names in FACE.items() for n in names} | {o.name for o in objs if on_face(o)}
is_face = lambda key: re.sub(r" (head|tail|side|corner)$", "", key) in FACE_PTS
print(f"motion check: {len(rigs)} rigs ({len(bones)} deform bones), {len(objs)} animated objects; "
      f"POP over {MIN_PX:g} px and {RATIO:g}x the steps around it", flush=True)


def points():
    """{point name: (world position, position in its parent's frame or None, that frame's 3x3 in the world)} for
    this frame, only what renders. The parent frame is the parent bone's (the rig's, for a root bone), or the parent
    object's (or the bone it rides): a backpack snapping 25 cm off a walking hero moves 3.6x his walk in the world,
    but it is the only thing moving on his back."""
    pts = {}
    for rig, meshes in rigs.items():
        if not any(renders(m) for m in meshes):
            continue
        mw = rig.matrix_world
        for b in rig.data.bones:
            if not b.use_deform or b.length <= 1e-5:
                continue
            pb = rig.pose.bones[b.name]
            key = f"{rig.name}:{b.name}"
            squashed = False                         # the parent bone scaled flat: nothing to measure against
            if pb.parent is not None:
                fm = pb.parent.matrix
                squashed = flat(fm.to_3x3())
                inv, F3 = fm.inverted_safe(), (mw @ fm).to_3x3()
            else:
                inv, F3 = None, mw.to_3x3()
            for tag, ap in (("head", pb.head.copy()), ("tail", pb.tail.copy()),
                            ("side", pb.head + pb.x_axis * (0.5 * pb.length))):
                pts[f"{key} {tag}"] = (mw @ ap, None if squashed else (inv @ ap if inv is not None else ap), F3)
    for o in objs:
        if renders(o):
            mw = o.matrix_world
            inv = F3 = None
            par = o.parent
            if par is not None:
                fm = par.matrix_world
                if o.parent_type == "BONE" and par.type == "ARMATURE" and o.parent_bone in par.pose.bones:
                    fm = fm @ par.pose.bones[o.parent_bone].matrix
                if not flat(fm.to_3x3()):            # a parent scaled flat: measured in the world only
                    inv, F3 = fm.inverted_safe(), fm.to_3x3()
            for key, wp in ((o.name, mw.translation.copy()), (o.name + " corner", mw @ Vector(o.bound_box[6]))):
                pts[key] = (wp, inv @ wp if inv is not None else None, F3)
    return pts


def projector(cam):
    """world position -> (pixels per metre at its distance, whether it sits within the frame or a quarter frame
    around it) for a point in front of the camera, else None. Steps are the point's own move in the world times
    that scale: how far it moves on screen at its distance, whatever the camera does (a camera tracking the hero
    would otherwise hide his stutter; the camera's own moves are check_cameras.py's). A step counts when either end
    is within the frame: a forearm's side point flipped out of the frame on the very frame it rolled 180 degrees."""
    inv = cam.matrix_world.normalized().inverted()
    fr = cam.data.view_frame(scene=sc)
    ortho = cam.data.type == "ORTHO"
    d = -fr[0].z
    mnx, mxx, mny, mxy = fr[2].x, fr[1].x, fr[1].y, fr[0].y

    def proj(p):
        c = inv @ p
        z = -c.z
        if z <= 1e-4:
            return None
        s = 1.0 if ortho else d / z
        x = (c.x * s - mnx) / (mxx - mnx)
        y = (c.y * s - mny) / (mxy - mny)
        return W * s / (mxx - mnx), (-0.25 <= x <= 1.25 and -0.25 <= y <= 1.25)
    return proj


def med(v):
    v = sorted(v)
    return v[len(v) // 2] if v else 0.0


ms = sorted([m for m in sc.timeline_markers if m.camera], key=lambda m: m.frame)
shots = [(m.name, m.camera, m.frame, (ms[k + 1].frame - 1) if k + 1 < len(ms) else sc.frame_end)
         for k, m in enumerate(ms)] or [("SHOT", sc.camera, sc.frame_start, sc.frame_end)]
report, total = [], 0
for name, cam, f0, f1 in shots:
    if only and name not in only:
        continue
    if RANGE:
        f0, f1 = max(f0, RANGE[0]), min(f1, RANGE[1])
    if f1 - f0 < 3:
        continue
    whip_in, whip_out = bool(cam.get("whip_in", False)), bool(cam.get("whip_out", False))
    hand = bool(cam.get("shake", False)) or bool(cam.get("handheld", False))
    n = f1 - f0 + 1
    track = {}        # point -> per frame: (px per metre, world, in parent, parent 3x3, in frame), None behind the camera
    for k, f in enumerate(range(f0, f1 + 1)):
        sc.frame_set(f)
        proj = projector(cam)
        for key, (wp, rel, F3) in points().items():
            s = proj(wp)
            track.setdefault(key, [None] * n)[k] = (s[0], wp, rel, F3, s[1]) if s else None
    marked = set()
    if whip_in:
        marked |= set(range(0, min(n, round(0.23 * FPS))))
    if whip_out:
        marked |= set(range(max(0, n - round(0.17 * FPS)), n))
    pops, holds, jits, smears = {}, {}, {}, {}
    seen_at = [0] * n

    def analyse(vec, key, how):
        """POP, HOLD and JITTER on one series of steps (vectors in screen pixels at the point's distance)."""
        st = [v.length if v is not None else None for v in vec]
        for k in range(1, n):
            a = st[k]
            if a is None:
                continue
            nb = [st[j] for j in range(max(1, k - 5), min(n - 1, k + 5) + 1) if j != k and st[j] is not None]
            if len(nb) < 4:
                continue
            m = med(nb)
            if a >= MIN_PX and a >= RATIO * (m + 1):
                w = pops.setdefault(k, {})
                if key not in w or a / (m + 1) > w[key][0]:
                    w[key] = (round(a / (m + 1), 1), round(a), key, how)
            thr = max(0.5, 0.1 * m)
            if m >= MOVING and a <= thr and st[k - 1] is not None and st[k - 1] >= 0.4 * m:
                run = 2 if (k + 1 < n and st[k + 1] is not None and st[k + 1] <= thr) else 1
                k2 = k + run
                if k2 < n and st[k2] is not None and st[k2] >= 0.4 * m:
                    v1, v2 = vec[k - 1], vec[k2]
                    if v1.dot(v2) / (v1.length * v2.length + 1e-9) > 0.7:   # it goes on the same way: a stutter
                        holds.setdefault((k, run), {})[key] = (round(m), key, how)
        run, recent = 0, []
        for k in range(2, n):
            v1, v2 = vec[k - 1], vec[k]
            rev = (v1 is not None and v2 is not None and v1.length >= JIT and v2.length >= JIT and
                   v1.dot(v2) / (v1.length * v2.length) < -0.5)
            run = run + 1 if rev else 0
            if run == 3:
                jits.setdefault(k - 2, {})[key] = (round(med([vec[j].length for j in range(k - 3, k + 1)]), 1),
                                                   key, how)
            # SMEAR: shaking back and forth (2 or more reversals in the last 4 steps) fast enough that the shutter
            # draws it as a streak; measured in the world, since a smooth camera can't cancel a shake
            recent = (recent + [rev])[-4:]
            if how == "world" and SHUTTER > 0 and sum(recent) >= 2:
                streak = SHUTTER * med([vec[j].length for j in range(max(1, k - 4), k + 1) if vec[j] is not None])
                if streak >= SMEAR_PX:
                    w = smears.setdefault(key, {})
                    w[k] = max(w.get(k, 0.0), streak)

    for key, pos in track.items():
        world, local = [None], [None]
        for k in range(1, n):
            a, b = pos[k - 1], pos[k]
            if a is None or b is None or not (a[4] or b[4]):
                world.append(None)
                local.append(None)
                continue
            seen_at[k] += 1
            s = 0.5 * (a[0] + b[0])
            world.append((b[1] - a[1]) * s)
            local.append((b[3] @ (b[2] - a[2])) * s if a[2] is not None and b[2] is not None else None)
        analyse(world, key, "world")
        if any(v is not None for v in local):
            analyse(local, key, "on its parent")
    flags, rows = [], []
    spells = []                                      # SMEAR first: frames within 8 of each other are one spell
    for k in sorted({k for w in smears.values() for k in w}):
        if spells and k - spells[-1][-1] <= 8:
            spells[-1].append(k)
        else:
            spells.append([k])
    for sp in spells:
        a, b = sp[0], sp[-1]
        best = sorted(((max(v for kk, v in w.items() if a <= kk <= b), key) for key, w in smears.items()
                       if any(a <= kk <= b for kk in w)), reverse=True)
        face = [(v, p) for v, p in best if is_face(p)]
        body = [(v, p) for v, p in best if not is_face(p)]
        note = "handheld" if hand else ""
        rows.append(dict(kind="SMEAR", frame=f0 + a, frames=b - a + 1, points=len(best), on_face=bool(face),
                         face=[dict(point=p, streak_px=round(v, 1)) for v, p in face[:8]],
                         worst=[dict(point=p, streak_px=round(v, 1)) for v, p in best[:8]], note=note))
        part = lambda lst: f"{lst[0][1]} streak {lst[0][0]:.0f}px" + (f" (+{len(lst) - 1})" if len(lst) > 1 else "")
        flags.append(f"SMEAR f{f0 + a}-{f0 + b} " + (f"ON THE FACE {part(face)}" + (f"; body {part(body)}" if body else "")
                                                       if face else part(body)) + (f" [{note}]" if note else ""))
    groups = []                                      # frames running together are one event
    for k in sorted(pops):
        if groups and k == groups[-1][-1] + 1:
            groups[-1].append(k)
        else:
            groups.append([k])
    for gk in groups:
        best = {}
        for w in sorted((w for k in gk for w in pops[k].values()), reverse=True):
            best.setdefault(w[2], w)
        who = sorted(best.values(), reverse=True)
        f = f0 + gk[0]
        if any(seen_at[k] >= 6 and len(pops[k]) >= 0.6 * seen_at[k] for k in gk):
            kind = "ALL"
        elif len(gk) > 2:
            kind = "FAST"                            # 3+ frames much faster than around them: fast action, or not
        elif all(w[2].endswith(" side") for w in who):
            kind = "TWIST"
        else:
            kind = "POP"
        note = "whip" if any(k in marked for k in gk) else ("handheld" if hand else "")
        rows.append(dict(kind=kind, frame=f, frames=len(gk), points=len(who),
                         worst=[dict(point=w[2], px=w[1], x=w[0], measured=w[3]) for w in who[:5]], note=note))
        flags.append(f"{kind} f{f}" + (f"x{len(gk)}" if len(gk) > 1 else "") + f" {who[0][2]} {who[0][1]}px "
                     f"x{who[0][0]} {who[0][3]}" + (f" (+{len(who) - 1})" if len(who) > 1 else "") +
                     (f" [{note}]" if note else ""))
    for (k, run), d in sorted(holds.items()):
        who = sorted(d.values(), reverse=True)
        f = f0 + k
        note = "whip" if k in marked else ""
        rows.append(dict(kind="HOLD", frame=f, frames=run, points=len(who),
                         worst=[dict(point=w[1], moving_px=w[0], measured=w[2]) for w in who[:5]], note=note))
        flags.append(f"HOLD f{f}x{run} {who[0][1]} (moving {who[0][0]}px/f {who[0][2]})" +
                     (f" (+{len(who) - 1})" if len(who) > 1 else ""))
    for k, d in sorted(jits.items()):
        who = sorted(d.values(), reverse=True)
        f = f0 + k
        note = "handheld" if hand else ""
        rows.append(dict(kind="JITTER", frame=f, points=len(who), worst=[dict(point=w[1], px=w[0], measured=w[2])
                                                                        for w in who[:5]], note=note))
        flags.append(f"JITTER f{f} {who[0][1]} {who[0][0]:.0f}px {who[0][2]}" +
                     (f" (+{len(who) - 1})" if len(who) > 1 else "") + (f" [{note}]" if note else ""))
    total += len(rows)
    print(f"{'!!' if rows else '  '} {name:6s} {f0}-{f1} {len(track)} points" +
          ("  " + " | ".join(flags[:6]) + (f" | +{len(flags) - 6} more" if len(flags) > 6 else "") if flags else ""),
          flush=True)
    report.append(dict(name=name, camera=cam.name, frames=[f0, f1], points=len(track), flags=rows))
nsm = sum(1 for r in report for fl in r["flags"] if fl["kind"] == "SMEAR")
nface = sum(1 for r in report for fl in r["flags"] if fl["kind"] == "SMEAR" and fl["on_face"])
print(f"motion check: {total} flags in {len(report)} shots" +
      (f", {nsm} SMEAR ({nface} on a face: never deliberate)" if nsm else ""))
if out_json:
    json.dump(report, open(bpy.path.abspath(out_json), "w"), indent=1)
    print("wrote", out_json)
