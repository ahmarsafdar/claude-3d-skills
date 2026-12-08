"""camrig: a story-driven camera of its own for every shot of a Blender animation.

Use it from a build script that runs inside Blender:

    blender -b original.blend --factory-startup --python-exit-code 1 -P build_cams.py

    import sys, bpy
    sys.path.insert(0, "/path/to/cinematic-3d-animation/scripts")
    import camrig
    from camrig import S, orb, wld, rel, path, obj, bone

    at = camrig.subject(root="HeroRoot", forward="-Y", head=obj("Eye.L", "Eye.R"),
                        points={"chest": bone("HeroRig", "spine03"), "hand": bone("HeroRig", "hand.L")})
    SHOTS = [
        S("S01", 0.00, 2.40, 24, look="c", pos=orb(150, 6, 7.0), pos2=orb(130, 4, 5.0), ease="out",
          note=dict(move="Wide 24 mm creep in from behind", feel="Isolation before the trouble")),
        ...
    ]
    camrig.build(SHOTS, at, whips={"S05"}, report="//camera_plan.json")
    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath("//scene_cinematic.blend"))   # never over the original

Times are seconds from the scene's first frame, so cut times can come straight from the edit or the narration.
Each shot gets a camera "Cam<name>" parented to an empty "Cam<name>.aim" (it moves, and aims with TRACK_TO at
"Cam<name>.target"), plus "Cam<name>.subj" (what the shot frames) and, with depth of field, "Cam<name>.focus".
Everything is keyed on every frame with LINEAR interpolation, and a timeline marker bound to the camera sits on the
shot's first frame, so the scene renders the cut. Original cameras are left in the file, unbound.
A shot looking within 10 degrees of straight down or up holds its picture's up (TRACK_TO's Target Z) when world Z
up would spin or jump it there (S(up=...) and held_up); camrig prints a line for each one. orb() orbits the look
point. A build of one shot keeps to that shot's frames, so a single shot can be rebuilt on its own.

The at(t) contract (camrig.subject builds one): at(t) sets the scene to time t and returns a dict with
  "c"     the subject's centre           "f"  the way it faces (unit vector)     "u"  its up (unit vector)
  "head"  where faces are framed          + any named points the shots look at ("chest", "hand", "prop", ...)

S(name, t0, t1, lens, **move): every option, with examples, is in references/camrig.md of the skill.
Lenses use a 36 mm long side by default (full-frame terms, so 24 mm is wide and 85 mm is a portrait lens in either
orientation); build(..., sensor_mm=24) matches older scenes framed with a 24 mm vertical sensor.
"""
import bpy, math, json, os
from mathutils import Vector

Z = Vector((0.0, 0.0, 1.0))
# whip pans into a shot: seconds of swing in, seconds of swing out of the shot before, sideways swing as a fraction
# of the subject distance (capped at 3 m), and the roll kick in degrees
WHIP_IN, WHIP_OUT, WHIP_AMP, WHIP_ROLL = 0.13, 0.10, 0.45, 6.0
# the top-down guard: a shot looking within TOPDOWN_DEG of straight down or up whose level picture would turn faster
# than SPIN_DEG a frame, or whose view would change its turning speed by more than JERK_DEG in a frame (both at 30 fps,
# check_cameras' ROLL and JERK limits), gets a held up direction instead of world Z when that fixes it
# (S(..., up=...) overrides)
TOPDOWN_DEG, SPIN_DEG, JERK_DEG = 10.0, 6.0, 0.9
_SENS = {"fit": "VERTICAL", "mm": 36.0, "aspect": 9.0 / 16.0}


def fps():
    r = bpy.context.scene.render
    return r.fps / r.fps_base


def frame(t):
    """The scene frame t seconds after the scene's first frame."""
    return bpy.context.scene.frame_start + int(round(t * fps()))


def time_of(f):
    return (f - bpy.context.scene.frame_start) / fps()


# ---------------------------------------------------------------- shot specs
def orb(az, el, d):
    """Around the shot's LOOK point (S(look=...), default the head), not the subject's centre "c": az 0 in front of
    it, +90 at its left, 180 behind; el degrees above (+) or below (-) the look point; d metres from it. S(center=...)
    orbits something else. So el=0 puts the lens at the look point's height: on the Soyuz film E06 (look="base",
    orb(-35, 12, 2.9), planned as "low under the base") sat 0.6 m ABOVE the capsule's base, and showed a wall of hull
    instead of the nozzles under it. Check the lens height against what the shot must show."""
    return ("orb", float(az), float(el), float(d))


def wld(x, y, z):
    """A fixed world point."""
    return ("wld", Vector((x, y, z)))


def rel(x, y, z):
    """A world-axis offset from the subject: follows it without turning with it."""
    return ("rel", Vector((x, y, z)))


def path(keys):
    """Through several positions [(k, spec), ...] (k = 0..1 through the move): a smooth spline, at rest at both ends."""
    return ("path", [(float(k), spec) for k, spec in keys])


def S(name, t0, t1, lens, **kw):
    d = dict(name=name, t0=float(t0), t1=float(t1), lens=float(lens))
    d.update(kw)
    return d


def obj(*names):
    """A point on objects: the average of their world positions (two eye objects give the face)."""
    return ("obj", tuple(names))


def pt(name):
    """A camera position that rides a named subject point: subject(points={name: obj("Rig_Empty")}) and
    S(..., pos=pt(name)). The point is sampled every frame, so the lens follows a moving object (a boat, a cart)."""
    return ("pt", name)


def bone(rig, name, tail=False):
    """A point on an armature bone: its head (or tail) in world space."""
    return ("bone", rig, name, bool(tail))


def resolve(spec):
    """World position of an obj()/bone() spec at the scene's current frame."""
    if spec[0] == "obj":
        ps = [bpy.data.objects[n].matrix_world.translation for n in spec[1]]
        return sum(ps, Vector()) / len(ps)
    rig = bpy.data.objects[spec[1]]
    pb = rig.pose.bones[spec[2]]
    return rig.matrix_world @ (pb.tail if spec[3] else pb.head)


_AXES = {"X": (1, 0, 0), "-X": (-1, 0, 0), "Y": (0, 1, 0), "-Y": (0, -1, 0), "Z": (0, 0, 1), "-Z": (0, 0, -1)}


def _root_matrix(root):
    if isinstance(root, tuple) and root and root[0] == "bone":
        rig = bpy.data.objects[root[1]]
        return rig.matrix_world @ rig.pose.bones[root[2]].matrix
    return bpy.data.objects[root].matrix_world


def subject(root, forward="-Y", up="Z", head=None, points=None, centre=None):
    """Builds the at(t) the shots read.

    root     what says where the subject is and which way it faces: an object name, or bone(rig, name) when the
             character turns through a root bone rather than the object
    forward  the root's local axis that points the way the subject faces ("-Y" for most character rigs)
    up       the root's local up axis
    head     the face: obj("Eye.L", "Eye.R") or bone("Rig", "head"); default the centre
    points   extra named points: {"chest": bone("Rig", "spine03"), "prop": obj("Canister"), "x": callable() -> Vector}
    centre   the "c" point (default the root's origin)
    """
    fl, ul = Vector(_AXES[forward]), Vector(_AXES[up])

    def at(t):
        bpy.context.scene.frame_set(frame(t))
        bpy.context.view_layer.update()
        M = _root_matrix(root)
        rot = M.to_3x3().normalized()
        f = (rot @ fl).normalized()
        u = (rot @ ul).normalized()
        c = resolve(centre) if centre else M.translation.copy()
        s = {"c": c, "f": f, "u": u, "l": u.cross(f)}
        s["head"] = resolve(head) if head else c.copy()
        for k, spec in (points or {}).items():
            s[k] = resolve(spec) if isinstance(spec, tuple) else Vector(spec())
        return s
    return at


def shots_from_markers(scene=None):
    """The cut as it stands: [(name, t0, t1, camera name)] from the timeline markers bound to cameras, or one shot
    over the whole range with the scene camera. Use it to analyse the original and to keep its cut times."""
    sc = scene or bpy.context.scene
    rate = sc.render.fps / sc.render.fps_base
    ms = sorted([m for m in sc.timeline_markers if m.camera], key=lambda m: m.frame)
    if not ms:
        cam = sc.camera.name if sc.camera else None
        return [("SHOT", 0.0, (sc.frame_end + 1 - sc.frame_start) / rate, cam)]
    out = []
    for i, m in enumerate(ms):
        f1 = ms[i + 1].frame if i + 1 < len(ms) else sc.frame_end + 1
        out.append((m.name, (m.frame - sc.frame_start) / rate, (f1 - sc.frame_start) / rate, m.camera.name))
    return out


# ---------------------------------------------------------------- motion maths
EASE = {"inout": (0.0, 0.0), "soft": (0.7, 0.7), "in": (0.0, 1.8), "out": (1.8, 0.0), "linear": (1.0, 1.0)}


def ease(e, k):
    """Cubic Hermite from 0 to 1 with start/end speeds (v0, v1); monotone for these values."""
    k = min(1.0, max(0.0, k))
    v0, v1 = EASE[e] if isinstance(e, str) else e
    k2 = k * k
    k3 = k2 * k
    return (k3 - 2 * k2 + k) * v0 + (3 * k2 - 2 * k3) + (k3 - k2) * v1


def window(k, win):
    if not win:
        return min(1.0, max(0.0, k))
    a, b = win
    return min(1.0, max(0.0, (k - a) / max(b - a, 1e-6)))


def point(spec, s):
    if spec is None:
        return None
    if isinstance(spec, str):
        return s[spec].copy()
    if isinstance(spec, Vector):
        return spec.copy()
    if isinstance(spec, tuple) and spec and spec[0] in ("obj", "bone"):
        return resolve(spec)
    if isinstance(spec, (tuple, list)):
        return Vector(spec)
    return Vector(spec(s))


def gauss(vals, sigma):
    """Gaussian smoothing of a list of Vectors (sigma in samples), odd-reflected at the ends so a steady drift
    keeps its line instead of bending toward the edge values."""
    n = len(vals)
    if sigma < 0.3 or n < 3:
        return [v.copy() for v in vals]
    r = int(3 * sigma) + 1
    w = [math.exp(-0.5 * (i / sigma) ** 2) for i in range(-r, r + 1)]

    def at(j):
        if j < 0:
            return vals[0] * 2 - vals[min(n - 1, -j)]
        if j >= n:
            return vals[-1] * 2 - vals[max(0, 2 * (n - 1) - j)]
        return vals[j]
    out = []
    for i in range(n):
        acc = Vector((0.0, 0.0, 0.0))
        ws = 0.0
        for o, wj in zip(range(-r, r + 1), w):
            acc += at(i + o) * wj
            ws += wj
        out.append(acc / ws)
    return out


def level(f):
    fh = f - Z * f.dot(Z)
    if fh.length < 0.25:
        fh = Vector((0.0, -1.0, 0.0))
    F = fh.normalized()
    return F, Z.cross(F), Z.copy()          # (forward, left, up): left = up x forward


WORLD = (Vector((0.0, -1.0, 0.0)), Vector((1.0, 0.0, 0.0)), Z.copy())


def odir(B, az, el):
    F, L, U = B
    a, e = math.radians(az), math.radians(el)
    return (F * math.cos(a) + L * math.sin(a)) * math.cos(e) + U * math.sin(e)


def hermite_path(knots, k):
    """knots: [(k, Vector)] sorted; a C1 spline through them, at rest at both ends."""
    if k <= knots[0][0]:
        return knots[0][1].copy()
    if k >= knots[-1][0]:
        return knots[-1][1].copy()
    n = len(knots)
    m = []
    for i in range(n):
        if i == 0 or i == n - 1:
            m.append(Vector((0.0, 0.0, 0.0)))
        else:
            m.append((knots[i + 1][1] - knots[i - 1][1]) / max(knots[i + 1][0] - knots[i - 1][0], 1e-6))
    for i in range(n - 1):
        k0, p0 = knots[i]
        k1, p1 = knots[i + 1]
        if k0 <= k <= k1:
            h = max(k1 - k0, 1e-6)
            t = (k - k0) / h
            t2, t3 = t * t, t * t * t
            return (p0 * (2 * t3 - 3 * t2 + 1) + m[i] * h * (t3 - 2 * t2 + t)
                    + p1 * (-2 * t3 + 3 * t2) + m[i + 1] * h * (t3 - t2))
    return knots[-1][1].copy()


def place(spec, s, P, B, kk, dzs):
    kind = spec[0] if isinstance(spec, tuple) and spec and isinstance(spec[0], str) else None
    if kind == "orb":
        return P + odir(B, spec[1], spec[2]) * spec[3] * dzs
    if kind == "wld":
        return spec[1].copy()
    if kind == "rel":
        return P + spec[1]
    if kind == "pt":                  # a named subject point (subject(points={name: obj(...)})), read every frame
        return Vector(s[spec[1]])
    if kind == "path":
        knots = [(kq, place(sp, s, P, B, kq, dzs)) for kq, sp in spec[1]]
        return hermite_path(knots, kk)
    return Vector(spec(s, kk))


def cam_pos(sh, s, P, B, k, kk, dzs):
    a = sh["pos"]
    b = sh.get("pos2", a)
    if isinstance(a, tuple) and a and a[0] == "path":
        return place(a, s, P, B, window(k, sh.get("win")), dzs)     # the spline itself starts and ends at rest
    if isinstance(a, tuple) and isinstance(b, tuple) and a and b and a[0] == "orb" and b[0] == "orb":
        az = a[1] + (b[1] - a[1]) * kk
        el = a[2] + (b[2] - a[2]) * kk
        d = a[3] + (b[3] - a[3]) * kk
        return P + odir(B, az, el) * d * dzs
    pa = place(a, s, P, B, kk, dzs)
    pb = place(b, s, P, B, kk, dzs) if b is not a else pa
    return pa.lerp(pb, kk)


def _half(lens):
    """tan of the horizontal and vertical half-angles of the view for this lens."""
    t = (_SENS["mm"] / 2.0) / lens
    if _SENS["fit"] == "HORIZONTAL":
        return t, t / _SENS["aspect"]
    return t * _SENS["aspect"], t


def solve_target(C, A, sx, sy_top, lens, roll_deg, up=None):
    """The world point to give the TRACK_TO target so that A lands at (sx, sy_top) on screen (x from the left,
    y from the top) for a camera at C with this lens and dutch roll. The point sits at A's depth along the view
    axis, so the target also works as a focus distance. `up` is the constraint's up reference (world Z unless the
    shot holds its up: see held_up)."""
    U0 = Z if up is None else up
    th, tv = _half(lens)
    x, y = (2 * sx - 1) * th, (1 - 2 * sy_top) * tv
    r = math.radians(roll_deg)
    # the camera rolls by r about its view axis; the picture turns the other way, so ask for the point rotated by r
    xr, yr = x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)
    v = A - C
    if v.length < 1e-4:
        return A + Vector((0.0, 0.01, 0.0))
    D = v.normalized()
    for _ in range(12):
        right = D.cross(U0)
        right = right.normalized() if right.length > 1e-5 else Vector((1.0, 0.0, 0.0))
        up = right.cross(D)
        depth = max(v.dot(D), 1e-4)
        ex = v.dot(right) / depth - xr
        ey = v.dot(up) / depth - yr
        if abs(ex) < 1e-5 and abs(ey) < 1e-5:
            break
        D = (D + right * ex + up * ey).normalized()
    return C + D * max(v.dot(D), 0.05)


# ---------------------------------------------------------------- looking straight down or up
def from_vertical(D):
    """Degrees between the view D and straight down or up."""
    return math.degrees(math.acos(min(1.0, abs(D.z) / max(D.length, 1e-9))))


def level_up(D):
    """The picture's up for a level horizon (world Z across the view D), as TRACK_TO with world Z gives it. None when
    D is straight down or up, where it is undefined: near there it follows the view's heading, which swings 180
    degrees in a few frames when a subject passes under (or over) the lens."""
    u = Z - D * D.dot(Z)
    return u.normalized() if u.length > 1e-6 else None


def twist(D0, U0, D1, U1):
    """Degrees the picture turns about its centre from one frame to the next: the second frame's up U1 against the
    first's U0 carried along by the smallest turn of the view from D0 to D1. A level pan turns it by the pan times the
    sine of the tilt (2.5 degrees for 3.5 a frame at 45 down); the Soyuz R07 flip turned it about 45 a frame."""
    Ut = D0.rotation_difference(D1) @ U0
    return math.degrees(math.atan2(D1.dot(Ut.cross(U1)), Ut.dot(U1)))


def picture_motion(Ds, upref=None):
    """How these views move, with the picture's up from `upref` (None: world Z, a level picture as TRACK_TO gives):
    (fastest turn of the picture about its centre, its frame index, worst change of the view's turning speed, its
    frame index), in degrees a frame. Near straight down a level picture can spin (Soyuz R07), and the target solve
    can sit a few degrees on the wrong side of vertical and then jump across (a crane from overhead: 5.4 degrees in
    one frame)."""
    tw, tw_j, prev = 0.0, 0, None
    for j, D in enumerate(Ds):
        u = level_up(D) if upref is None else upref - D * upref.dot(D)
        if u is None or u.length < 1e-9:
            continue
        u = u.normalized()
        if prev is not None:
            t = abs(twist(prev[0], prev[1], D, u))
            if t > tw:
                tw, tw_j = t, j
        prev = (D, u)
    om = [math.degrees(a.angle(b, 0.0)) for a, b in zip(Ds, Ds[1:])]
    jk, jk_j = 0.0, 0
    for k in range(1, len(om)):
        if abs(om[k] - om[k - 1]) > jk:
            jk, jk_j = abs(om[k] - om[k - 1]), k + 1
    return tw, tw_j, jk, jk_j


def held_up(Ds, margin=20.0):
    """One up reference for a whole shot that looks (nearly) straight down or up, for its TRACK_TO in place of world
    Z, so the picture can't flip (Soyuz R07: a fixed lens over a falling capsule spun 180 degrees in 3 frames; fixed
    by holding the opening up, final_fixes.steady_roll). It is the opening picture's up laid flat, the way the shot
    first tilts, then raised toward Z only as far as needed to stay `margin` degrees off every view of the shot, so a
    crane from overhead to the horizon still ends level. Returns (reference, its smallest angle to a view)."""
    H = None
    for D in Ds:                                   # the first frame with a heading: its level up laid flat
        u = level_up(D)
        if u is not None and Vector((u.x, u.y, 0.0)).length > 0.05:
            H = Vector((u.x, u.y, 0.0)).normalized()
            break
    if H is None:
        if min(from_vertical(D) for D in Ds) > margin:     # level all through: world Z is already clear of them
            return Z.copy(), min(from_vertical(D) for D in Ds)
        H = Vector((0.0, 1.0, 0.0))                        # straight down or up all through: the top toward +Y
    best = None
    for k in range(0, 18):
        phi = math.radians(5.0 * k)
        R = (H * math.cos(phi) + Z * math.sin(phi)).normalized()
        m = min(math.degrees(math.acos(min(1.0, abs(R.dot(D))))) for D in Ds)
        if best is None or m > best[1]:
            best = (R, m)
        if m >= margin:
            return R, m
    return best


# ---------------------------------------------------------------- Blender helpers
def iter_fcurves(idblock):
    """F-curves of an ID's action, for both classic and layered (Blender 4.4+) actions."""
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, "fcurves") and act.fcurves is not None:
        try:
            return list(act.fcurves)
        except Exception:
            pass
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for cb in strip.channelbags:
                out.extend(cb.fcurves)
    return out


def _interp(idblock, mode):
    for fc in iter_fcurves(idblock):
        for kp in fc.keyframe_points:
            kp.interpolation = mode


def _empty(name, size=0.08):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.empty_display_size = size
    return o


def _noise(obj, strength, scale, f0=None, f1=None, seed=0.0):
    for fc in iter_fcurves(obj):
        if fc.data_path != "location":
            continue
        m = fc.modifiers.new("NOISE")
        m.scale = scale
        m.strength = strength
        m.phase = seed * 13.7 + fc.array_index * 41.3
        if f0 is not None:
            m.use_restricted_range = True
            m.frame_start = f0
            m.frame_end = f1
            m.blend_in = 1
            m.blend_out = min(6, max(1, (f1 - f0) // 2))


def _cleanup(name):
    """Removes what an earlier build made for this shot, so a build can run again in the same file."""
    for o in list(bpy.data.objects):
        n = o.name
        if n == "Cam" + name or n.startswith("Cam" + name + ".") or n in ("Fill" + name, "Rim" + name):
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data is not None and data.users == 0:
                if isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)


def _onoff(ld, watts, f0, last):
    """Light energy on for this shot's frames only, on whole frames (two keys that round onto the same frame leave
    the light burning from frame 1)."""
    for f, e in ((f0 - 1, 0.0), (f0, watts), (max(f0, last), watts), (last + 1, 0.0)):
        ld.energy = e
        ld.keyframe_insert("energy", frame=f)
    _interp(ld, "CONSTANT")


# ---------------------------------------------------------------- the build
def build(SHOTS, at, whips=(), seed0=0, report=None, sensor_mm=36.0, replace_markers=True, order=None):
    """Builds every shot camera, binds each to a timeline marker at its first frame, and returns a per-shot summary
    (also written to `report`, a path or a //blend-relative path, for the shot report and the comparison labels).

    whips            names of shots to enter with a whip pan (a key beat; keep the edit's whoosh on that cut)
    sensor_mm        the frame's long side in mm (36 = full-frame lens feel)
    replace_markers  unbind the original camera markers inside the span these shots cover
    order            the whole film's shot names in order, when SHOTS is only one scene file's shots: a shot whips
                     out when the FILM's next shot whips in. Without it the next shot in SHOTS decides, which in a
                     film split over scene files hands a shot the whip-out of a shot it never cuts to (the tsunami
                     film's W15 whipped off the hero into an insert because the coast file's next shot, W21, whips
                     in). A shot's own whip_out=True/False overrides both.
    """
    sc = bpy.context.scene
    r = sc.render
    aspect = (r.resolution_x * r.pixel_aspect_x) / (r.resolution_y * r.pixel_aspect_y)
    if (r.resolution_x, r.resolution_y) == (1920, 1080):
        # the Zama film (2026-11-18): its build set the 1080x1920 frame only at render time, so every lens fitted the
        # short side (1.8x wider than planned) and every shot and tag track was composed for a landscape frame
        print("camrig: WARNING the frame is 1920x1080, Blender's default. Set the film's real resolution BEFORE build(): "
              "the sensor fit, the framing and every screen position are computed for the frame found here.", flush=True)
    _SENS.update(aspect=aspect, mm=float(sensor_mm), fit="HORIZONTAL" if aspect >= 1.0 else "VERTICAL")
    FPS = fps()
    whips = set(whips)
    film_next = dict(zip(order, list(order)[1:])) if order else None
    names = {sh["name"] for sh in SHOTS}
    span0 = frame(min(sh["t0"] for sh in SHOTS))
    span1 = frame(max(sh["t1"] for sh in SHOTS))
    if replace_markers:
        for m in list(sc.timeline_markers):
            if m.name in names or (m.camera is not None and not m.camera.get("camrig") and span0 <= m.frame < span1):
                sc.timeline_markers.remove(m)
    summary = []
    first_cam = None
    for i, sh in enumerate(SHOTS):
        name, t0, t1 = sh["name"], sh["t0"], sh["t1"]
        _cleanup(name)
        f0, fe = frame(t0), frame(t1)
        # the shot's own frames: frame(t1) is the next shot's first, often after the subject jumps, which must not
        # leak into this shot's smoothing. Only a shot that ends the film keeps its end frame: the last of SHOTS, at
        # or past the scene's last frame, and the last of `order` if given. (Before 2026-11-20 the last of SHOTS
        # always kept it, so rebuilding ONE shot of a film let the next shot's first frame into its smoothing: the
        # Soyuz E06 rebuild's orbit rose 11 m at its end. The last shot of a split film's scene file had it too.)
        last_in_film = (i + 1 == len(SHOTS) and fe >= sc.frame_end
                        and (film_next is None or film_next.get(name) is None))
        frames = list(range(f0, fe + 1 if last_in_film else fe))
        if not frames:
            raise ValueError(f"shot {name} has no frames ({t0}-{t1} s)")
        n = len(frames)
        whip_in = name in whips
        if "whip_out" in sh:
            whip_out = bool(sh["whip_out"])
        elif film_next is not None:
            whip_out = film_next.get(name) in whips
        else:
            whip_out = i + 1 < len(SHOTS) and SHOTS[i + 1]["name"] in whips

        # ---- sample the subject; obj()/bone() specs and callables are read right after at() sets each frame
        rack = sh.get("rack")
        specs = {"look": sh.get("look", "head"), "look2": sh.get("look2"), "center": sh.get("center"),
                 "focus": sh.get("focus")}
        if rack:
            specs["rack_a"] = None if rack[2] == "subj" else rack[2]
            specs["rack_b"] = None if rack[3] == "subj" else rack[3]
        S_, V = [], []
        for f in frames:
            s = at(time_of(f))
            S_.append(s)
            V.append({k: point(v, s) for k, v in specs.items() if v is not None})
        sig = sh.get("smooth", 0.25) * FPS
        P = gauss([v["look"] for v in V], sig)
        P2 = gauss([v["look2"] for v in V], sig) if "look2" in V[0] else None
        Cc = gauss([v["center"] for v in V], sig) if "center" in V[0] else None

        basis = sh.get("basis", "lock")
        if basis == "world":
            Bs = [WORLD] * n
        elif basis == "smooth":
            fs = gauss([s["f"] for s in S_], sh.get("bsmooth", 0.6) * FPS)
            Bs = [level(f) for f in fs]
        elif basis == "body":
            Bs = [(s["f"].normalized(), s["u"].cross(s["f"]).normalized(), s["u"].normalized()) for s in S_]
        else:
            j = {"lock0": 0, "lock1": n - 1}.get(basis, n // 2)
            Bs = [level(S_[j]["f"])] * n

        lens0 = sh["lens"]
        lens2 = sh.get("lens2")
        fstop = sh.get("fstop")

        # ---- camera objects
        cd = bpy.data.cameras.new("Cam" + name)
        cd.lens = lens0
        cd.clip_start = sh.get("clip_start", 0.02)
        cd.clip_end = sh.get("clip_end", 250000.0)
        cd.sensor_fit = _SENS["fit"]
        if _SENS["fit"] == "HORIZONTAL":
            cd.sensor_width = _SENS["mm"]
        else:
            cd.sensor_height = _SENS["mm"]
        cam = bpy.data.objects.new("Cam" + name, cd)
        sc.collection.objects.link(cam)
        tgt = _empty("Cam" + name + ".target", 0.1)
        aim = _empty("Cam" + name + ".aim", 0.1)
        subj = _empty("Cam" + name + ".subj", 0.06)
        con = aim.constraints.new("TRACK_TO")
        con.target = tgt
        con.track_axis = "TRACK_NEGATIVE_Z"
        con.up_axis = "UP_Y"
        cam.parent = aim
        cam.rotation_mode = "XYZ"
        focus = None
        if fstop:
            focus = _empty("Cam" + name + ".focus", 0.05)
            cd.dof.use_dof = True
            cd.dof.focus_object = focus
            cd.dof.aperture_fstop = fstop
        cam["camrig"] = True
        cam["subject"] = str(sh.get("look", "head")) if isinstance(sh.get("look", "head"), str) else "custom"
        cam["insert"] = bool(sh.get("insert", False))
        cam["whip_in"] = whip_in
        cam["whip_out"] = whip_out

        # ---- the move, frame by frame
        e = sh.get("ease", "inout")
        win = sh.get("win")
        scr0 = sh.get("scr", (0.5, 0.38))
        scr1 = sh.get("scr2", scr0)
        r0, r1 = sh.get("roll", (0.0, 0.0))
        lag = sh.get("lag", 0.0)
        alpha = 1.0 - math.exp(-(1.0 / FPS) / lag) if lag > 0 else 1.0
        Cs, Ts, Rs, Ls, As_raw = [], [], [], [], []
        Aim, Sx, Sy = [], [], []
        A_prev = None
        for j, s in enumerate(S_):
            k = j / max(n - 1, 1)
            kk = ease(e, window(k, win))
            L = lens0
            if lens2:
                L = lens0 + (lens2 - lens0) * ease(sh.get("zease", e), window(k, sh.get("zwin", win)))
            dzs = (L / lens0) if sh.get("dz") else 1.0
            A = P[j]
            if P2 is not None:
                A = P[j].lerp(P2[j], ease(sh.get("lease", "inout"), window(k, sh.get("lwin", (0.0, 1.0)))))
            As_raw.append(A)
            # orbit round the subject (a pan/tilt reveal when look2 is set), round `center`, or round the
            # travelling aim (follow_aim: a crane or a slide along the body)
            ctr = Cc[j] if Cc is not None else (A if sh.get("follow_aim") else P[j])
            C = cam_pos(sh, s, ctr, Bs[j], k, kk, dzs)
            if A_prev is not None and alpha < 1.0:
                A = A_prev.lerp(A, alpha)
            A_prev = A
            sx = scr0[0] + (scr1[0] - scr0[0]) * kk
            sy = scr0[1] + (scr1[1] - scr0[1]) * kk
            R = r0 + (r1 - r0) * kk
            Cs.append(C); Ls.append(L); Rs.append(R)
            Aim.append(A); Sx.append(sx); Sy.append(sy)
            Ts.append(solve_target(C, A, sx, sy, L, R))

        # ---- the picture's up. TRACK_TO keeps world Z up, which is undefined looking straight down or up: there
        # the picture follows the view's heading and flips 180 degrees when the subject passes under the lens (Soyuz
        # R07, 3 frames), and the target solve can sit on the wrong side of vertical, then jump across. A shot that
        # comes within TOPDOWN_DEG of vertical, whose level picture would spin or jerk there, holds one up direction
        # instead (held_up) when that removes it. S(up="level") keeps world Z, up="hold" always holds, up=(x, y, z)
        # gives the direction (the picture's top toward it).
        upref = None
        mode = sh.get("up", "auto")
        Ds = [(Ts[j] - Cs[j]).normalized() for j in range(n)]
        near = min(from_vertical(D) for D in Ds)
        why = ""
        s30 = 30.0 / FPS
        if isinstance(mode, (tuple, list, Vector)):
            upref = Vector(mode).normalized()
        elif mode == "hold":
            upref, _m = held_up(Ds)
        elif mode == "auto":
            if near < TOPDOWN_DEG:
                tw, tw_j, jk, jk_j = picture_motion(Ds)
                if tw > SPIN_DEG * s30 or jk > JERK_DEG * s30 ** 2:
                    cand, _m = held_up(Ds)
                    Tc = [solve_target(Cs[j], Aim[j], Sx[j], Sy[j], Ls[j], Rs[j], up=cand) for j in range(n)]
                    tw2, _a, jk2, _b = picture_motion([(Tc[j] - Cs[j]).normalized() for j in range(n)], cand)
                    if tw > SPIN_DEG * s30 and tw2 <= SPIN_DEG * s30:
                        upref, why = cand, f"a level picture would turn {tw:.0f} deg in a frame (f{frames[tw_j]})"
                    elif jk > JERK_DEG * s30 ** 2 and jk2 < 0.5 * jk:
                        upref, why = cand, (f"a level picture's view would jerk {jk:.1f} deg a frame at "
                                            f"f{frames[min(jk_j, n - 1)]} (held: {jk2:.2f})")
        elif mode != "level":
            raise ValueError(f"shot {name}: up={mode!r} (auto, level, hold or a direction)")
        if upref is not None:
            Ts = [solve_target(Cs[j], Aim[j], Sx[j], Sy[j], Ls[j], Rs[j], up=upref) for j in range(n)]
            Ds = [(Ts[j] - Cs[j]).normalized() for j in range(n)]
            way = "down" if Ds[min(range(n), key=lambda j: from_vertical(Ds[j]))].z < 0 else "up"
            toward = f"({upref.x:.2f}, {upref.y:.2f}, {upref.z:.2f})"
            if mode == "auto":
                print(f"camrig: {name} looks within {near:.1f} deg of straight {way}, where {why}: its up is held "
                      f"toward {toward} instead of world Z", flush=True)
            else:
                print(f"camrig: {name} holds its up toward {toward} (up={mode!r})", flush=True)
            # where the horizon can show (the view 30+ degrees off vertical), how far the held up rolls it
            worst = (0.0, None, 0.0)
            close = min(math.degrees(math.acos(min(1.0, abs(upref.dot(D))))) for D in Ds)
            for j, D in enumerate(Ds):
                lu = level_up(D)
                fv = from_vertical(D)
                if lu is None or fv < 30.0:
                    continue
                U = upref - D * upref.dot(D)
                if U.length < 1e-6:
                    continue
                a = math.degrees(U.normalized().angle(lu, 0.0))
                if a > worst[0]:
                    worst = (a, frames[j], fv)
            if worst[0] > 3.0:
                print(f"camrig: WARNING {name}: the held up rolls the horizon {worst[0]:.0f} deg at f{worst[1]} (the "
                      f"view {worst[2]:.0f} deg off vertical there). Look at those frames; S(up='level') keeps world Z "
                      f"up, S(up=(x, y, z)) picks the direction.", flush=True)
            if close < 10.0:
                print(f"camrig: WARNING {name}: the held up comes within {close:.0f} deg of the view, where the "
                      f"picture can turn fast: give S(up=(x, y, z)) a direction across the shot's views.", flush=True)
            con.use_target_z = True
            tgt.rotation_mode = "QUATERNION"
            tgt.rotation_quaternion = upref.to_track_quat("Z", "Y")
            cam["up_held"] = [round(upref.x, 4), round(upref.y, 4), round(upref.z, 4)]
        UP = upref if upref is not None else Z

        # ---- whips: the camera swings in from the left; the shot before swings out to the right
        def right_at(j):
            d = Ts[j] - Cs[j]
            rr = d.cross(UP)
            return rr.normalized() if rr.length > 1e-5 else Vector((1.0, 0.0, 0.0))
        if whip_in:
            n_in = max(1, round(WHIP_IN * FPS))
            for j in range(min(n_in, n)):
                amp = min((Cs[j] - Ts[j]).length, 3.0) * WHIP_AMP
                Ts[j] = Ts[j] - right_at(j) * amp * (1.0 - ease("out", j / n_in))
            n_r = max(1, round(0.17 * FPS))
            for j in range(min(n_r + 1, n)):
                Rs[j] += WHIP_ROLL * (1.0 - j / n_r)
        if whip_out:
            n_out = max(1, round(WHIP_OUT * FPS))
            jl = n - 1
            for j in range(max(0, jl - n_out), jl + 1):
                w = ease("in", (j - (jl - n_out)) / n_out)
                amp = min((Cs[j] - Ts[j]).length, 3.0) * WHIP_AMP
                Ts[j] = Ts[j] + right_at(j) * amp * w

        # ---- focus points (the subject, `focus`, or a rack between two points)
        Fs = None
        if focus is not None:
            base = gauss([v["focus"] for v in V], sig) if "focus" in V[0] else P
            Fs = []
            for j in range(n):
                p = base[j]
                if rack:
                    ka, kb = rack[0], rack[1]
                    pa = P[j] if specs["rack_a"] is None else V[j]["rack_a"]
                    pb = P[j] if specs["rack_b"] is None else V[j]["rack_b"]
                    p = pa.lerp(pb, ease("inout", window(j / max(n - 1, 1), (ka, kb))))
                Fs.append(p)

        # ---- keys
        animate_lens = lens2 is not None
        for j, f in enumerate(frames):
            aim.location = Cs[j]; aim.keyframe_insert("location", frame=f)
            tgt.location = Ts[j]; tgt.keyframe_insert("location", frame=f)
            subj.location = P[j] if sh.get("rim_on") == "look" else As_raw[j]
            subj.keyframe_insert("location", frame=f)
            cam.rotation_euler = (0.0, 0.0, math.radians(Rs[j])); cam.keyframe_insert("rotation_euler", index=2, frame=f)
            if animate_lens:
                cd.lens = Ls[j]; cd.keyframe_insert("lens", frame=f)
            if Fs is not None:
                focus.location = Fs[j]; focus.keyframe_insert("location", frame=f)
        # one key past the shot's last frame, continuing the move. With the shutter opening on the frame
        # (motion_blur_position START) the last frame's blur samples up to a shutter length later, where the camera
        # would otherwise sit still: a whip out ended on one sharp frame after its blurred ones.
        if n >= 2 and not last_in_film:
            f1 = frames[-1] + 1
            aim.location = Cs[-1] * 2.0 - Cs[-2]; aim.keyframe_insert("location", frame=f1)
            tgt.location = Ts[-1] * 2.0 - Ts[-2]; tgt.keyframe_insert("location", frame=f1)
            cam.rotation_euler = (0.0, 0.0, math.radians(2.0 * Rs[-1] - Rs[-2]))
            cam.keyframe_insert("rotation_euler", index=2, frame=f1)
            if animate_lens:
                cd.lens = 2.0 * Ls[-1] - Ls[-2]; cd.keyframe_insert("lens", frame=f1)
            if Fs is not None:
                focus.location = Fs[-1] * 2.0 - Fs[-2]; focus.keyframe_insert("location", frame=f1)
        for o in (aim, tgt, subj, cam) + ((focus,) if focus else ()):
            _interp(o, "LINEAR")
        if animate_lens:
            _interp(cd, "LINEAR")

        # ---- handheld energy and jolts, as an angle at the subject's depth
        depth = sum((Ts[j] - Cs[j]).length for j in range(n)) / n
        if sh.get("shake"):
            deg, per = sh["shake"]
            _noise(tgt, depth * math.tan(math.radians(deg)), per, seed=seed0 + i)
        for (ti, deg, nf) in sh.get("impacts", ()):
            fi = frame(ti)
            _noise(tgt, depth * math.tan(math.radians(deg)), 2.5, fi - 1, fi + nf, seed=seed0 + i + 0.5)

        last = frames[-1]
        # ---- optional soft face fill: 1 m from the face toward the camera; never seen in glass or mirrors
        fill_w = sh.get("fill")
        if fill_w:
            ld = bpy.data.lights.new("Fill" + name, "AREA"); ld.size = 0.6; ld.color = (1.0, 0.93, 0.86)
            ld.use_shadow = False
            ld.specular_factor = 0.0
            lo = bpy.data.objects.new("Fill" + name, ld); sc.collection.objects.link(lo)
            lo.visible_glossy = False
            fc_ = lo.constraints.new("TRACK_TO"); fc_.target = subj
            fc_.track_axis = "TRACK_NEGATIVE_Z"; fc_.up_axis = "UP_Y"
            for j, f in enumerate(frames):
                d = (Cs[j] - P[j])
                d = d.normalized() if d.length > 1e-4 else Vector((0.0, -1.0, 0.0))
                rgt = (Ts[j] - Cs[j]).cross(UP)
                rgt = rgt.normalized() if rgt.length > 1e-5 else Vector((1.0, 0.0, 0.0))
                up = rgt.cross((Ts[j] - Cs[j]).normalized())
                lo.location = P[j] + d * 1.0 + rgt * 0.35 + up * 0.25
                lo.keyframe_insert("location", frame=f)
            _interp(lo, "LINEAR")
            _onoff(ld, fill_w, f0, last)

        # ---- optional cool rim light behind the subject, relative to this shot's camera
        rim_w = sh.get("rim")
        if rim_w:
            ld = bpy.data.lights.new("Rim" + name, "AREA"); ld.shape = "DISK"; ld.size = 1.2
            ld.color = sh.get("rim_color", (0.72, 0.84, 1.0)); ld.use_shadow = False
            lo = bpy.data.objects.new("Rim" + name, ld); sc.collection.objects.link(lo)
            rc = lo.constraints.new("TRACK_TO"); rc.target = subj
            rc.track_axis = "TRACK_NEGATIVE_Z"; rc.up_axis = "UP_Y"
            for j in sorted({0, n // 2, n - 1}):
                T = P[j] if sh.get("rim_on") == "look" else As_raw[j]
                back = T - Cs[j]
                dist = max(back.length, 0.5)
                back.normalize()
                side = back.cross(Z)
                side = side.normalized() if side.length > 1e-4 else Vector((1.0, 0.0, 0.0))
                lo.location = T + back * min(dist, 3.0) * 0.9 + Z * min(dist, 3.0) * 0.55 + side * 0.6
                lo.keyframe_insert("location", frame=frames[j])
            dmid = (Cs[n // 2] - P[n // 2]).length
            _onoff(ld, rim_w * min(max((dmid / 2.5) ** 2, 0.12), 4.0), f0, last)

        m = sc.timeline_markers.new(name, frame=f0)
        m.camera = cam
        first_cam = first_cam or cam

        # ---- summary for the report
        dists = [(Cs[j] - P[j]).length for j in range(n)]
        travel = sum((Cs[j + 1] - Cs[j]).length for j in range(n - 1))
        summary.append(dict(name=name, t0=round(t0, 3), t1=round(t1, 3), lens=round(lens0, 1),
                            lens2=round(lens2, 1) if lens2 else None, fstop=fstop,
                            dmin=round(min(dists), 2), dmax=round(max(dists), 2), travel=round(travel, 2),
                            roll=[r0, r1], shake=sh.get("shake"), whip_in=whip_in, insert=bool(sh.get("insert")),
                            up="held" if upref is not None else "level", note=sh.get("note", {})))
    if first_cam is not None:
        sc.camera = first_cam
    if report:
        report = bpy.path.abspath(report)
        if os.path.dirname(report):
            os.makedirs(os.path.dirname(report), exist_ok=True)
        json.dump(summary, open(report, "w"), indent=1)
    return summary
