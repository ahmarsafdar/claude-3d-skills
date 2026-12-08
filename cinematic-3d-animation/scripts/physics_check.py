"""Checks that the characters move like real people under real physics, before the render. The user's rule
(2026-11-15): "the movement of the character should look real", and "the physics of the character also should look
real". For every character it works out the centre of mass from the skeleton (the body's real mass split: trunk
50 %, each thigh 10 %, head 8 %, each shin 4.65 %, ...), finds what holds him up on every frame (any of his skin,
clothes or shoes within 2.5 cm of a floor, a seat, a step or a rock top), and tests the motion against the laws a
real body obeys.

    blender -b scene.blend --factory-startup -P physics_check.py -- [physics.json] [--rig RIG[,RIG]]
                 [--frames 1-4368] [--free SHOT[,SHOT]|all] [--support OBJECT[,OBJECT]] [--mu 0.8] [--g 9.81]
                 [SHOT ...]

Flags, per shot. "!!" marks those the shot camera sees (some of him in the frame); hidden ones are listed without it.
  TIPPING  his weight is outside what holds him up. The point where the ground has to push (the centre of mass,
           shifted by how hard he speeds up or slows down: the zero-moment point) lies more than 5 cm outside the
           outline of his contacts for 0.2 s or more. He would fall over: leaning past his feet while standing still,
           a foot lifted before his weight moves over the other one, a push or a pull without leaning into it.
  SKID     he speeds up, stops or turns harder than the ground's grip allows: horizontal acceleration over --mu (0.8,
           shoe or skin on rock or earth) times the ground's push, for 0.1 s or more. A walk that starts at full
           speed, a dead stop from a run, the whole body yanked sideways on planted feet.
  FLOATY   0.17 s or more with nothing under him, coming down slower than gravity (under 0.7 g on the arc fitted to
           his centre of mass): a jump that hangs, a fall that drifts. Real is 1 g, 9.8 m/s2: a 1 m drop takes
           0.45 s, a 30 cm hop is 0.5 s in the air. When he should be standing or sitting, it means his contact
           floats (nothing within 2.5 cm under him): see interaction_check.py feet.
  STEERS   changing course in the air (over 0.3 g sideways): nothing in the air can push him.
  DROPS    coming down faster than gravity: over 1.5 g in the air, or over 1.25 g down with something under him
           (a floor can push, never pull).
  SKATE    a part of him that carries his weight slides along what it rests on: over 1 cm a frame (0.3 m/s) for
           0.13 s or more, at the lowest level he touches (the floor he kneels or stands on, the bed he lies on). A
           shoe, a knee or a seat gliding. A hand on a steering wheel or a calf brushing a sofa isn't judged.
           (interaction_check.py feet tests feet against their own planted height; this tests whatever touches.)
  JOINT    a joint past what a body can do: a knee bending backward (its kneecap pointing more than 120 degrees
           from its foot, the joints alone deciding) or a bent knee pointing over 70 degrees away from its foot,
           a knee folded past 160 degrees or an elbow past 155, a wrist bent over 90 degrees from its rest, an
           ankle 45 up or 65 down from its rest, the head turned over 85 degrees from the chest or tipped over 70,
           the spine twisted over 55. These are IK flips, wrong pole targets and keys pushed too far. Which way is
           backward for an elbow depends on the rig's bone roll (this film's animation bends MPFB's forearm about
           its Z, while the rest pose bends it about X), so a backward elbow is judged by eye on the sheet.
  STATUE   1 s or more with no bone of his body (below the face) moving 1.5 mm: no breath, no sway, a mannequin.
           A living body is never that still.
The physics flags (TIPPING, SKID, FLOATY, STEERS, DROPS, SKATE) use the motion smoothed over a third of a second, the
scale on which a body's weight reads; shaking is motion_check.py's JITTER and SMEAR. --free names shots where ground
physics doesn't apply (water, space, a ride, a body carried or hanging): only JOINT and STATUE run there. --support
adds objects that move but hold him (a raft, a cart): by default only objects that don't move are supports, so a
prop he holds never counts. Parts of a character (meshes deformed by the rig or parented to it) are never supports.
Heavy modifiers on the characters (Subdivision, Multires, Geometry Nodes such as fur) are switched off while it runs,
for speed; nothing is saved.
Braced: on frames where a part of him 30 cm or more above what he stands on touches something steep (a hand or a
shoulder on a wall, climbing over a sill, a car's door or seat back), the ground alone doesn't hold him, so TIPPING
and SKID aren't judged there; the shot's line says how long he was braced.
Flags it can't judge: a character riding something that moves (pass the shot to --free, or the ride to --support), a
seat sliding on a chair while his feet are on the floor (only the lowest level is tested for SKATE), a stylised
cartoon world (all of this assumes real weight; this user's films want it).

Measured (2026-11-15). The fire film's review copy (4,368 frames at 30 fps; 2 minutes alone, 3.5 on a busy machine):
in 44 of its 67 shots (34 in view) he kneels or sits on nothing. Under his centre of mass his body is 8-20 cm above
the floor, and only his feet and shins touch it. Seen from the side at floor height his kneecaps hover and his seat
floats 14 cm up; the stills, the shot cameras, clip, contact and feet had all missed it (fur hems and framing hide
the gap). It also found his feet skating 1.3-2.3 cm a frame through the cold hook (H01-H06), 9 holds frozen for
1.1-3.7 s, wrists bent 91-124 degrees past rest with his hands flat on the ground, hops landing at 1.6 g and 3 g,
and two jumps floating at 0.7 g. The lightning rod film (3 characters): its 0.77 s triumph jump came out clean; a
climb, a car ride and a sofa read as braced; it found his feet skating in a walk and a dance, and a static shock
blowing him 4 m backward on gliding feet (R05: 3.5 g on the ground, the feet sliding 28 cm a frame).

Fix: move the hips over the support before a foot lifts; lean into a push; ease every start and stop over
6-10 frames; time falls and jumps from the height (t = sqrt(2h/g)); plant what rests; re-aim IK poles; add breath
and weight shifts to holds. Then run it again. Look at each flag in Blender or on a sheet; the end of the run prints
the interaction_check.py sheet command for the worst moments.
"""
import bpy, sys, json, math, re
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts, only, out_json = {}, [], None
i = 0
while i < len(argv):
    a = argv[i]
    if a.startswith("--"):
        opts[a[2:]] = argv[i + 1] if i + 1 < len(argv) else ""
        i += 2
        continue
    if a.endswith(".json"):
        out_json = a
    else:
        only.append(a)
    i += 1

sc = bpy.context.scene
FPS = sc.render.fps / sc.render.fps_base
DT = 1.0 / FPS
UNIT = sc.unit_settings.scale_length or 1.0      # metres per Blender unit
M = 1.0 / UNIT                                   # one metre in Blender units
G = float(opts.get("g", 9.81)) * M               # gravity in Blender units
MU = float(opts.get("mu", 0.8))
RANGE = tuple(int(x) for x in opts["frames"].split("-")) if "frames" in opts else None
FREE = {s for s in opts.get("free", "").split(",") if s}
SUPPORT = {bpy.data.objects[n] for n in opts.get("support", "").split(",") if n in bpy.data.objects}
TOUCH, PEN, CELL = 0.025 * M, 0.12 * M, 0.02 * M  # contact gap, deepest still counted as resting on it, grid cell
SM = max(3, round(0.17 * FPS))                   # half-window of the smoothing (5 frames at 30 fps)
nf = lambda sec: max(2, round(sec * FPS))
deg = math.degrees


def renders(o):
    if o.hide_render or not getattr(o, "visible_camera", True):
        return False
    v = o.get("vis")
    try:
        return v is None or float(v) > 0.05
    except (TypeError, ValueError):
        return True


def hangs_from(o, rig):
    p = o.parent
    while p is not None:
        if p == rig:
            return True
        p = p.parent
    return False


# ------------------------------------------------------------------------------------------------ skeletons
ROLES = (("thigh", r"(upper_?leg|upleg|thigh|femur)\d*"), ("shin", r"(lower_?leg|shin|calf|tibia|leg)\d*"),
         ("foot", r"foot\d*"), ("toe", r"(toe|ball)[\w\-.]*"), ("upperarm", r"(upper_?arm|arm|humerus)\d*"),
         ("forearm", r"(lower_?arm|fore_?arm|radius|ulna)\d*"), ("hand", r"(hand|wrist)\d*"),
         ("finger", r"(finger|thumb|metacarpal|f_|palm|hand(thumb|index|middle|ring|pinky)|index|middle|ring|pinky)"
                    r"[\w\-.]*"),
         ("neck", r"neck\w*"), ("head", r"head"))
KNUCKLE = r"finger[2-5]-1|f_(index|middle|ring|pinky)\.01|hand(index|middle|ring|pinky)1|(index|middle|ring|pinky)_?0?1"


def parse(name):
    """(side 'L', 'R' or '', base name in lower case) with sides, DEF-/ORG- and Rigify's .001 taken off."""
    n = re.sub(r"\.\d{3}$", "", name.split(":")[-1])
    side = ""
    m = re.search(r"[._\-\s](l|left|r|right)$", n, re.I)
    if m:
        side, n = ("L" if m.group(1)[0] in "lL" else "R"), n[:m.start()]
    else:
        m = re.match(r"(Left|Right)(?=[A-Z0-9_])|(left|right)[._\-]|([lLrR])[._\-]", n)
        if m:
            tok = next(g for g in m.groups() if g)
            side, n = ("L" if tok[0] in "lL" else "R"), n[m.end():]
    return side, re.sub(r"^(def|org|mch)[-_.]", "", n, flags=re.I).lower()


def skeleton(rig):
    """The joints and frames the checks use, found by bone name (MPFB, Rigify, Mixamo and the like), or the reason
    there are none."""
    bones = [b for b in rig.data.bones if b.use_deform] or list(rig.data.bones)
    role = {}
    for b in bones:
        s, base = parse(b.name)
        for r, rx in ROLES:
            if re.fullmatch(rx, base):
                role[b.name] = (r, s)
                break
    raw = {b.name.split(":")[-1].lower(): b for b in bones}

    def top(r, s):
        c = [b for b in bones if role.get(b.name) == (r, s)]
        t = [b for b in c if not (b.parent and role.get(b.parent.name) == (r, s))]
        return t[0] if t else None

    def end(r, s):
        c = [b for b in bones if role.get(b.name) == (r, s)]
        e = [b for b in c if not any(role.get(ch.name) == (r, s) for ch in b.children)]
        return e[0] if e else None

    head = next((b for b in bones if role.get(b.name, ("",))[0] == "head"), None) or raw.get("def-spine.006") \
        or raw.get("spine.006")
    neck = top("neck", "") or raw.get("def-spine.004") or raw.get("spine.004") or head
    P, missing = {}, []
    for s in "LR":
        ch = {r: top(r, s) for r in ("thigh", "shin", "foot", "upperarm", "forearm", "hand")}
        missing += [f"{r}.{s}" for r, b in ch.items() if b is None]
        if any(b is None for b in ch.values()):
            continue
        fe, he = end("foot", s), end("hand", s)
        toes = [c for c in fe.children if role.get(c.name, ("",))[0] == "toe"]
        fingers = [b for b in bones if role.get(b.name) == ("finger", s) and re.fullmatch(KNUCKLE, parse(b.name)[1])]
        P[f"hip{s}"], P[f"knee{s}"], P[f"ankle{s}"] = [(ch["thigh"], 0)], [(ch["shin"], 0)], [(ch["foot"], 0)]
        P[f"ball{s}"] = [(t, 0) for t in toes] or [(fe, 1)]
        P[f"shoulder{s}"], P[f"elbow{s}"], P[f"wrist{s}"] = [(ch["upperarm"], 0)], [(ch["forearm"], 0)], [(ch["hand"], 0)]
        P[f"knuckle{s}"] = [(b, 0) for b in fingers] or [(he, 1)]
    if head is None:
        missing.append("head")
    if missing:
        return None, "no " + ", ".join(missing)
    P["neck"], P["top"] = [(neck, 0)], [(head, 1)]
    hipc_rest = (P["hipL"][0][0].head_local + P["hipR"][0][0].head_local) / 2
    chain, b = [], neck.parent
    while b is not None:
        if b.head_local.z > hipc_rest.z - 0.05 * M:
            chain.append(b)
        b = b.parent
    P["spine"] = [(b, 0) for b in reversed(chain)]
    left_anc = []
    b = P["hipL"][0][0]
    while b is not None:
        left_anc.append(b)
        b = b.parent
    b = P["hipR"][0][0].parent
    while b is not None and b not in left_anc:
        b = b.parent
    pelvis, chest = b or (chain[-1] if chain else neck), neck.parent or neck
    # the rest frame of the body: left from the hips, up to the neck, forward from those (checked against the toes)
    rest = lambda key: sum((bb.head_local if w == 0 else bb.tail_local for bb, w in P[key]), Vector()) / len(P[key])
    left = (rest("hipL") - rest("hipR")).normalized()
    up = rest("neck") - hipc_rest
    up = (up - left * up.dot(left)).normalized()
    fwd = left.cross(up)
    if (rest("ballL") - rest("ankleL")).dot(fwd) < 0:
        fwd = -fwd
    loc = lambda bone, v: bone.matrix_local.to_3x3().transposed() @ v     # a rest direction in a bone's own frame
    REF = {"head_f": (head, loc(head, fwd)), "chest_f": (chest, loc(chest, fwd)), "chest_u": (chest, loc(chest, up)),
           "pelvis_f": (pelvis, loc(pelvis, fwd)), "pelvis_u": (pelvis, loc(pelvis, up)), "pelvis_l": (pelvis, loc(pelvis, left))}
    under_head = {x.name for x in head.children_recursive}
    segs = [(b, role.get(b.name, ("", parse(b.name)[0]))) for b in bones
            if b.name not in under_head and b.length > 1e-5]
    R = dict(points={k: v for k, v in P.items() if isinstance(v, list)}, ref=REF, segs=segs, head=head,
             pelvis=pelvis, chest=chest)
    J = {k: np.array(rest(k)) for k in R["points"] if k != "spine"}
    J["spine"] = [np.array(bb.head_local) for bb, _ in P["spine"]]
    sole = rest("ankleL").z - 0.065 * M                       # the ankle joint sits about 6.5 cm above the sole
    R["rest"] = dict(height=(rest("top").z - sole) * UNIT, com=float(com_of(J)[2] - sole),
                     ankle=[ang(J[f"ankle{s}"] - J[f"knee{s}"], J[f"ball{s}"] - J[f"ankle{s}"]) for s in "LR"],
                     wrist=[ang(J[f"wrist{s}"] - J[f"elbow{s}"], J[f"knuckle{s}"] - J[f"wrist{s}"]) for s in "LR"])
    return R, ""


def ang(u, v):
    return deg(math.atan2(np.linalg.norm(np.cross(u, v)), float(np.dot(u, v))))


def unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


# Winter (2009), from Dempster: (mass share, from, to, centre of mass along the segment)
LIMBS = [(0.100, "hip", "knee", 0.433), (0.0465, "knee", "ankle", 0.433), (0.0145, "ankle", "ball", 0.50),
         (0.028, "shoulder", "elbow", 0.436), (0.016, "elbow", "wrist", 0.430), (0.006, "wrist", "knuckle", 0.506)]
TRUNK = [(0.142, 0.12), (0.139, 0.42), (0.216, 0.73)]          # pelvis, abdomen, thorax along hips -> neck


def com_of(J):
    tot = np.zeros(3)
    for s in "LR":
        for w, a, b, t in LIMBS:
            tot += w * (J[a + s] + t * (J[b + s] - J[a + s]))
    tot += 0.081 * (J["neck"] + 0.62 * (J["top"] - J["neck"]))
    line = [(J["hipL"] + J["hipR"]) / 2] + list(J["spine"]) + [J["neck"]]
    lens = [np.linalg.norm(line[k + 1] - line[k]) for k in range(len(line) - 1)]
    total = sum(lens) or 1.0
    for w, frac in TRUNK:
        d, k = frac * total, 0
        while k < len(lens) - 1 and d > lens[k]:
            d -= lens[k]
            k += 1
        t = d / lens[k] if lens[k] > 1e-9 else 0.0
        tot += w * (line[k] + t * (line[k + 1] - line[k]))
    return tot


def hull(pts):
    pts = sorted(set(pts))
    if len(pts) <= 2:
        return pts
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def seg_near(q, a, b):
    ab = (b[0] - a[0], b[1] - a[1])
    L2 = ab[0] ** 2 + ab[1] ** 2
    t = 0.0 if L2 < 1e-18 else max(0.0, min(1.0, ((q[0] - a[0]) * ab[0] + (q[1] - a[1]) * ab[1]) / L2))
    return (a[0] + t * ab[0], a[1] + t * ab[1])


def outside(poly, q):
    """(distance from q to the convex polygon, 0 inside; the nearest point on it)"""
    if len(poly) == 1:
        return math.dist(q, poly[0]), poly[0]
    if len(poly) >= 3 and all((poly[(k + 1) % len(poly)][0] - poly[k][0]) * (q[1] - poly[k][1]) -
                              (poly[(k + 1) % len(poly)][1] - poly[k][1]) * (q[0] - poly[k][0]) >= 0
                              for k in range(len(poly))):
        return 0.0, q
    best = None
    for k in range(len(poly) if len(poly) >= 3 else 1):
        p = seg_near(q, poly[k], poly[(k + 1) % len(poly)])
        d = math.dist(q, p)
        if best is None or d < best[0]:
            best = (d, p)
    return best


def runs(ks, min_len, gap=1):
    out = []
    for k in sorted(ks):
        if out and k - out[-1][1] <= gap + 1:
            out[-1][1] = k
        else:
            out.append([k, k])
    return [(a, b) for a, b in out if b - a + 1 >= min_len]


def sg(y):
    """Savitzky-Golay (quadratic) velocity and acceleration over +-SM frames; NaN at the ends."""
    k = np.arange(-SM, SM + 1, dtype=float)
    N, S2, S4 = 2 * SM + 1, (k ** 2).sum(), (k ** 4).sum()
    w1, w2 = k / S2, (N * k ** 2 - S2) / (N * S4 - S2 ** 2)
    v, a = np.full(y.shape, np.nan), np.full(y.shape, np.nan)
    for i in range(SM, len(y) - SM):
        seg = y[i - SM:i + SM + 1]
        v[i], a[i] = w1 @ seg / DT, 2 * (w2 @ seg) / DT ** 2
    return v, a


# ------------------------------------------------------------------------------------------------ the characters
rig_meshes = {}
for o in sc.objects:
    for m in getattr(o, "modifiers", []):
        if m.type == "ARMATURE" and m.object is not None and m.object.type == "ARMATURE" and o.type == "MESH":
            rig_meshes.setdefault(m.object, set()).add(o)
want = [n for n in opts.get("rig", "").split(",") if n]
CHARS, CHAR_ALL = {}, set()
for rig, meshes in rig_meshes.items():
    parts = set(meshes) | {o for o in sc.objects if o.type == "MESH" and hangs_from(o, rig)}
    CHAR_ALL |= parts | {rig}
    if want and rig.name not in want:
        continue
    R, why = skeleton(rig)
    if R is None:
        print(f"   {rig.name}: skipped ({why}): no human skeleton found by bone names", flush=True)
        continue
    R["rig"], R["parts"] = rig, sorted(parts, key=lambda o: o.name)
    R["body"] = max(meshes, key=lambda o: len(o.data.vertices))
    R["rigid"] = {o.name: None for o in parts if o not in meshes and not any(
        m.type == "ARMATURE" for m in o.modifiers)}
    CHARS[rig.name] = R
    for o in parts:                                   # speed: no subdivision or fur while measuring (nothing is saved)
        for m in o.modifiers:
            if m.type in ("SUBSURF", "MULTIRES", "NODES") and m.show_viewport:
                m.show_viewport = False
    rr = R["rest"]
    print(f"physics check: {rig.name}: {len(parts)} parts, body {R['body'].name}; {rr['height']:.2f} m tall, centre "
          f"of mass {rr['com'] * UNIT:.2f} m up at rest ({rr['com'] * UNIT / rr['height'] * 100:.0f} % of his height; "
          f"real people 55-57 %)", flush=True)
    if not 0.5 < rr["height"] < 2.6:
        print(f"   !! {rig.name} is {rr['height']:.2f} m tall in this scene's units: gravity is {G / M:.2f} m/s2 in "
              f"metres; if the scene isn't in metres, pass --g scaled to it", flush=True)
if not CHARS:
    sys.exit("physics check: no character with a human skeleton (thighs, shins, feet, arms, hands, head)")


def projector(cam):
    inv = cam.matrix_world.normalized().inverted()
    fr = cam.data.view_frame(scene=sc)
    ortho = cam.data.type == "ORTHO"
    d = -fr[0].z
    mnx, mxx, mny, mxy = fr[2].x, fr[1].x, fr[1].y, fr[0].y

    def inside(p):
        c = inv @ p
        z = -c.z
        if z <= 1e-4:
            return False
        s = 1.0 if ortho else d / z
        x, y = (c.x * s - mnx) / (mxx - mnx), (c.y * s - mny) / (mxy - mny)
        return 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0
    return inside


def sample(R):
    """This frame's joints (world), bone frames for the joint checks, bone segments for naming contacts."""
    rig = R["rig"]
    mw, pb = rig.matrix_world, rig.pose.bones
    J = {}
    for k, lst in R["points"].items():
        if k == "spine":
            J[k] = [np.array(mw @ pb[b.name].head) for b, _ in lst]
        else:
            J[k] = np.mean([np.array(mw @ (pb[b.name].head if w == 0 else pb[b.name].tail)) for b, w in lst], axis=0)
    F = {}
    for k, (b, v) in R["ref"].items():
        F[k] = unit(np.array((mw @ pb[b.name].matrix).to_3x3() @ v))
    S = np.array([[tuple(mw @ pb[b.name].head), tuple(mw @ pb[b.name].tail)] for b, _ in R["segs"]], np.float32)
    return J, F, S


def part_verts(R, dg):
    out = {}
    for o in R["parts"]:
        if not renders(o):
            continue
        if o.name in R["rigid"]:
            if R["rigid"][o.name] is None:
                me = o.data
                co = np.empty(len(me.vertices) * 3, np.float32)
                me.vertices.foreach_get("co", co)
                R["rigid"][o.name] = co.reshape(-1, 3)
            loc = R["rigid"][o.name]
            mw = np.array(o.matrix_world, np.float32)
        else:
            oe = o.evaluated_get(dg)
            me = oe.to_mesh()
            try:
                co = np.empty(len(me.vertices) * 3, np.float32)
                me.vertices.foreach_get("co", co)
            finally:
                oe.to_mesh_clear()
            loc = co.reshape(-1, 3)
            mw = np.array(oe.matrix_world, np.float32)
        if len(loc):
            out[o.name] = loc @ mw[:3, :3].T + mw[:3, 3]
    return out


TIMEMODS = {"PARTICLE_SYSTEM", "FLUID", "CLOTH", "SOFT_BODY", "DYNAMIC_PAINT", "OCEAN", "WAVE", "BUILD", "ARMATURE",
            "MESH_CACHE", "MESH_SEQUENCE_CACHE", "EXPLODE", "HOOK", "LATTICE", "MESH_DEFORM", "SURFACE_DEFORM"}
TIMENODES = {"GeometryNodeInputSceneTime", "GeometryNodeSimulationInput", "GeometryNodeSimulationOutput"}


def fcurves_of(idb):
    ad = getattr(idb, "animation_data", None)
    act = ad.action if ad else None
    out = list(ad.drivers) if ad else []
    if act is not None:
        out += list(getattr(act, "fcurves", None) or [])
        for layer in getattr(act, "layers", []):
            for strip in layer.strips:
                for cb in getattr(strip, "channelbags", []):
                    out += list(cb.fcurves)
    return out


def uses_time(tree, seen):
    if tree is None or tree.name in seen:
        return False
    seen.add(tree.name)
    return any(n.bl_idname in TIMENODES or (n.bl_idname == "GeometryNodeGroup" and uses_time(n.node_tree, seen))
               for n in tree.nodes)


def changes_shape(o):
    """Geometry that changes over time: simulations, particles, deformers, Geometry Nodes reading the time (bursts of
    sparks, breath puffs), keyed modifier inputs or shape keys."""
    if any(m.type in TIMEMODS or (m.type == "NODES" and uses_time(m.node_group, set()))
           for m in getattr(o, "modifiers", [])):
        return True
    if any(fc.data_path.startswith("modifiers[") for fc in fcurves_of(o)):
        return True
    keys = getattr(getattr(o, "data", None), "shape_keys", None)
    return bool(keys and fcurves_of(keys))


def moving_in(f_list):
    """Names of objects whose place changes across these frames (visibility keys alone don't count)."""
    mats = {}
    for f in f_list:
        sc.frame_set(f)
        for o in sc.objects:
            if o not in CHAR_ALL:
                mats.setdefault(o.name, []).append([v for row in o.matrix_world for v in row])
    return {n for n, ms in mats.items() if max(abs(a - b) for m in ms[1:] for a, b in zip(ms[0], m)) > 1e-5}


def support_bvh(lo, hi, extra_moving, moving=frozenset()):
    """One BVH of what can hold him up inside the box lo..hi: objects that render and keep their place and shape
    through the shot (or --support), instances included, never a character."""
    dg = bpy.context.evaluated_depsgraph_get()
    V, T, n = [], [], 0
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type != "MESH":
            continue
        src = (inst.parent.original if inst.is_instance and inst.parent else ob.original)
        if ob.original in CHAR_ALL or src in CHAR_ALL or not renders(src):
            continue
        still = src.name not in moving and not changes_shape(src) and not changes_shape(ob.original)
        if not still and src not in SUPPORT:
            continue
        if (src in SUPPORT and not still) != extra_moving:
            continue
        mw = inst.matrix_world
        cs = [mw @ Vector(c) for c in ob.bound_box]
        if (max(c.x for c in cs) < lo[0] or min(c.x for c in cs) > hi[0] or max(c.y for c in cs) < lo[1] or
                min(c.y for c in cs) > hi[1] or max(c.z for c in cs) < lo[2] or min(c.z for c in cs) > hi[2]):
            continue
        me = ob.to_mesh()
        try:
            me.calc_loop_triangles()
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            tri = np.empty(len(me.loop_triangles) * 3, np.int64)
            me.loop_triangles.foreach_get("vertices", tri)
        finally:
            ob.to_mesh_clear()
        if not len(tri):
            continue
        m4 = np.array(mw, np.float64)
        w = co.reshape(-1, 3).astype(np.float64) @ m4[:3, :3].T + m4[:3, 3]
        tri = tri.reshape(-1, 3)
        tl, th = w[tri].min(1), w[tri].max(1)
        keep = ((th[:, 0] >= lo[0]) & (tl[:, 0] <= hi[0]) & (th[:, 1] >= lo[1]) & (tl[:, 1] <= hi[1]) &
                (th[:, 2] >= lo[2]) & (tl[:, 2] <= hi[2]))
        tri = tri[keep]
        if not len(tri):
            continue
        used, inv = np.unique(tri, return_inverse=True)
        V.append(w[used])
        T.append(inv.reshape(-1, 3) + n)
        n += len(used)
    if not V:
        return None
    V, T = np.concatenate(V), np.concatenate(T)
    return BVHTree.FromPolygons([tuple(v) for v in V.tolist()], [tuple(t) for t in T.tolist()])


def heightfield(bvh, x0, y0, nx, ny, ztop, zbot):
    """Up to 6 surfaces facing up, per 2 cm cell, from ztop down to zbot (NaN where none)."""
    L = np.full((ny, nx, 6), np.nan, np.float32)
    down = Vector((0.0, 0.0, -1.0))
    for iy in range(ny):
        y = y0 + (iy + 0.5) * CELL
        for ix in range(nx):
            x = x0 + (ix + 0.5) * CELL
            z, k = ztop, 0
            while k < 6 and z > zbot:
                loc, nrm, idx, d = bvh.ray_cast(Vector((x, y, z)), down, z - zbot)
                if loc is None:
                    break
                if nrm.z > 0.3:
                    L[iy, ix, k] = loc.z
                    k += 1
                z = loc.z - 1e-4 * M
    return L


def gaps(V, grid):
    """For each point: its gap above the highest support surface no more than PEN above it (inf if none)."""
    L, x0, y0, nx, ny = grid
    ix = np.clip(((V[:, 0] - x0) / CELL).astype(np.int64), 0, nx - 1)
    iy = np.clip(((V[:, 1] - y0) / CELL).astype(np.int64), 0, ny - 1)
    Lv = L[iy, ix]
    with np.errstate(invalid="ignore"):
        ok = Lv <= (V[:, 2:3] + PEN)
    s = np.where(ok, Lv, -np.inf).max(1)
    return V[:, 2] - s, s


def word_dir(vec, F):
    f, l = F["pelvis_f"][:2], F["pelvis_l"][:2]
    a, b = float(np.dot(vec, f)), float(np.dot(vec, l))
    if abs(a) >= abs(b):
        return "forward" if a > 0 else "backward"
    return "to his left" if b > 0 else "to his right"


LABEL = {"thigh": "thigh", "shin": "shin", "foot": "foot", "toe": "foot", "upperarm": "arm", "forearm": "forearm",
         "hand": "hand", "finger": "hand", "neck": "head", "head": "head"}


def names_of(points, S, R, hipz):
    """Which body part each contact point belongs to: the nearest bone of the skeleton."""
    if not len(points):
        return []
    a, b = S[:, 0][None], S[:, 1][None]
    p = points[:, None]
    ab = b - a
    t = np.clip(((p - a) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-12), 0, 1)
    d = np.linalg.norm(p - (a + t[..., None] * ab), axis=-1)
    out = []
    roles = [rs[0] for _, rs in R["segs"]]
    for pt, row, k in zip(points, d, d.argmin(1)):
        r, s = R["segs"][k][1]
        if r in ("shin", "forearm"):
            end = ("foot", "toe") if r == "shin" else ("hand", "finger")
            alt = [j for j, rr in enumerate(roles) if rr in end and R["segs"][j][1][1] == s]
            if alt and min(row[j] for j in alt) < 1.25 * row[k] + 0.02 * M:
                r = end[0]
        side = {"L": "left ", "R": "right "}.get(s, "")
        out.append(side + LABEL[r] if r in LABEL else ("seat" if pt[2] < hipz + 0.1 * M else "body"))
    return out


# ------------------------------------------------------------------------------------------------ shots
ms = sorted([m for m in sc.timeline_markers if m.camera], key=lambda m: m.frame)
shots = [(m.name, m.camera, m.frame, (ms[k + 1].frame - 1) if k + 1 < len(ms) else sc.frame_end)
         for k, m in enumerate(ms)] or [("SHOT", sc.camera, sc.frame_start, sc.frame_end)]
report = dict(file=bpy.data.filepath, fps=FPS, g=G / M, mu=MU, characters={}, shots=[])
for name, R in CHARS.items():
    report["characters"][name] = dict(height_m=round(R["rest"]["height"], 3),
                                      com_rest_m=round(float(R["rest"]["com"]) * UNIT, 3))
counts, worst_moments = {}, []
for shot, cam, f0, f1 in shots:
    if only and shot not in only:
        continue
    if RANGE:
        f0, f1 = max(f0, RANGE[0]), min(f1, RANGE[1])
    if f1 - f0 < 2:
        continue
    free = "all" in FREE or shot in FREE
    frames = list(range(f0, f1 + 1))
    data = {n: [] for n in CHARS}
    for f in frames:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        inside = projector(cam) if cam else (lambda p: True)
        for n, R in CHARS.items():
            if not renders(R["body"]):
                data[n].append(None)
                continue
            J, F, S = sample(R)
            keys = [J["top"], J["neck"], (J["hipL"] + J["hipR"]) / 2, J["wristL"], J["wristR"], J["ankleL"],
                    J["ankleR"]]
            seen = any(inside(Vector(tuple(k))) for k in keys)
            data[n].append(dict(J=J, F=F, S=S, V=part_verts(R, dg), seen=seen, com=com_of(J)))
    for n, R in CHARS.items():
        D = data[n]
        live = [k for k, d in enumerate(D) if d is not None]
        if len(live) < 3:
            continue
        flags = []
        # ---- contacts: a height grid of the supports under everywhere he goes in this shot
        allv = np.concatenate([np.concatenate(list(D[k]["V"].values())) for k in live if D[k]["V"]])
        lo = allv.min(0) - 0.3 * M
        hi = allv.max(0) + 0.3 * M
        lo[2], hi[2] = allv[:, 2].min() - 1.0 * M, allv[:, 2].max() + 0.3 * M
        contacts = [None] * len(D)
        if not free:
            fm = frames[len(frames) // 2]
            moved = moving_in([frames[0], frames[-1], fm])          # ends on the middle frame: built there
            bvh = support_bvh(lo, hi, False, moved)
            moving = [o for o in SUPPORT if o.name in moved or changes_shape(o)]
            nx, ny = int((hi[0] - lo[0]) / CELL) + 1, int((hi[1] - lo[1]) / CELL) + 1
            grid = (heightfield(bvh, lo[0], lo[1], nx, ny, hi[2], lo[2]), lo[0], lo[1], nx, ny) if bvh else None
            prev = {}
            for k in live:
                d = D[k]
                if moving:
                    sc.frame_set(frames[k])
                    mb = support_bvh(lo, hi, True, moved)
                    mgrid = (heightfield(mb, lo[0], lo[1], nx, ny, hi[2], lo[2]), lo[0], lo[1], nx, ny) if mb else None
                pts, surf, slide, under, each = [], [], {}, math.inf, {}
                for pn, V in d["V"].items():
                    best = None
                    for gr in [g for g in (grid, mgrid if moving else None) if g is not None]:
                        gp, s = gaps(V, gr)
                        best = (gp, s) if best is None else (np.minimum(best[0], gp), np.maximum(best[1], s))
                    if best is None:
                        continue
                    gp, s = best
                    c = gp <= TOUCH
                    near = np.hypot(V[:, 0] - d["com"][0], V[:, 1] - d["com"][1]) < 0.2 * M
                    if near.any():
                        under = min(under, float(gp[near].min()))
                    if c.any():
                        pts.append(V[c])
                        surf.append(s[c])
                    each[pn] = (V, c, s)
                floor = float(min(x.min() for x in surf)) if surf else None
                for pn, (V, c, s) in each.items():
                    # sliding counts where his weight rests: the lowest level he touches (the floor he kneels or
                    # stands on, the bed he lies on), not a hand on a steering wheel or a calf brushing a sofa
                    if pn in prev and len(prev[pn][0]) == len(V) and floor is not None:
                        both = c & prev[pn][1] & (s <= floor + 0.10 * M)
                        if both.any():
                            mv = np.hypot(V[both, 0] - prev[pn][0][both, 0], V[both, 1] - prev[pn][0][both, 1])
                            slide[pn] = (V[both], mv)
                    prev[pn] = (V, c)
                # braced: a part of him well above what he stands on touches something steep (a hand or a shoulder
                # on a wall, climbing over a sill). The ground alone doesn't hold him then: balance isn't judged
                braced = False
                if bvh is not None and floor is not None:
                    allp = np.concatenate([V for V, _, _ in each.values()])
                    for p in allp[::max(1, len(allp) // 1500)]:
                        if p[2] < floor + 0.3 * M:
                            continue
                        loc_, nrm, _, dist_ = bvh.find_nearest(Vector(tuple(p)), TOUCH)
                        if loc_ is not None and abs(nrm.z) < 0.6:
                            braced = True
                            break
                P = np.concatenate(pts) if pts else np.zeros((0, 3), np.float32)
                hipz = float((d["J"]["hipL"][2] + d["J"]["hipR"][2]) / 2)
                cell = {}
                if len(P):
                    keyp = np.round(P[:, :2] / (0.005 * M)).astype(np.int64)
                    _, first = np.unique(keyp, axis=0, return_index=True)
                    sub = P[first]
                    labels = names_of(sub[::max(1, len(sub) // 400)], d["S"], R, hipz)
                    cell = dict(hull=hull([tuple(map(float, p[:2])) for p in sub]),
                                zs=float(np.median(np.concatenate(surf))), parts=sorted(set(labels)))
                sl = {}
                for pn, (pts_b, mv) in slide.items():
                    labs = names_of(pts_b[::max(1, len(pts_b) // 200)], d["S"], R, hipz)
                    mvs = mv[::max(1, len(pts_b) // 200)]
                    for lab in set(labs):
                        vals = [m for m, l in zip(mvs, labs) if l == lab]
                        if len(vals) >= 3:
                            sl[lab] = max(sl.get(lab, 0.0), float(np.median(vals)))
                cell["slide"], cell["under"], cell["braced"] = sl, under, braced
                contacts[k] = cell
        # ---- whole-body physics on the centre of mass, per run of frames where he renders
        com = np.array([D[k]["com"] if D[k] is not None else [np.nan] * 3 for k in range(len(D))])
        acc = np.full(com.shape, np.nan)
        for a, b in runs(live, 2 * SM + 1, gap=0):
            for ax in range(3):
                acc[a:b + 1, ax] = sg(com[a:b + 1, ax])[1]
        cand = {x: {} for x in ("TIPPING", "SKID", "DROPS", "SKATE")}
        air, braced_n = [], 0
        if not free:
            for k in live:
                c = contacts[k]
                if not c or not c.get("hull"):
                    air.append(k)
                    continue
                if c.get("braced"):
                    braced_n += 1
                if np.isnan(acc[k]).any() or c.get("braced"):
                    for lab, v in c.get("slide", {}).items():
                        if v > 0.3 * M * DT:
                            cand["SKATE"].setdefault(lab, {})[k] = v
                    continue
                a = acc[k]
                fz = a[2] + G
                ah = float(np.hypot(a[0], a[1]))
                if fz > 0.25 * G:
                    zmp = com[k, :2] - (com[k, 2] - c["zs"]) * a[:2] / fz
                    dist, near = outside(c["hull"], (float(zmp[0]), float(zmp[1])))
                    if dist > 0.05 * M:
                        cand["TIPPING"][k] = (dist, word_dir(np.array(zmp) - np.array(near), D[k]["F"]),
                                              ", ".join(c["parts"]), c["under"])
                if ah > MU * max(fz, 0.0) + 0.5 * M:
                    cand["SKID"][k] = (ah / G, MU * max(fz, 0.0) / G)
                if a[2] < -1.25 * G:
                    cand["DROPS"][k] = (-a[2] / G, "with something under him")
                for lab, v in c.get("slide", {}).items():
                    if v > 0.3 * M * DT:
                        cand["SKATE"].setdefault(lab, {})[k] = v
            for kind, need in (("TIPPING", nf(0.2)), ("SKID", nf(0.1)), ("DROPS", nf(0.1))):
                for a, b in runs(list(cand[kind]), need):
                    ks = [k for k in range(a, b + 1) if k in cand[kind]]
                    if kind == "TIPPING":
                        w = max(ks, key=lambda k: cand[kind][k][0])
                        v = cand[kind][w]
                        text = (f"his weight lands {v[0] * UNIT * 100:.0f} cm {v[1]} of what holds him up ({v[2]}): "
                                f"he would fall")
                        if v[3] > 0.03 * M:
                            text += (f"; under his centre of mass the lowest of him is {v[3] * UNIT * 100:.0f} cm above "
                                     f"the surface: sitting or kneeling on nothing?")
                        val = v[0] * UNIT * 100
                    elif kind == "SKID":
                        w = max(ks, key=lambda k: cand[kind][k][0])
                        v = cand[kind][w]
                        text = f"speeds up, stops or turns at {v[0]:.2f} g on the ground; its grip allows {v[1]:.2f} g"
                        val = v[0]
                    else:
                        w = max(ks, key=lambda k: cand[kind][k][0])
                        v = cand[kind][w]
                        text = f"comes down at {v[0]:.2f} g {v[1]}: faster than gravity"
                        val = v[0]
                    flags.append(dict(kind=kind, frames=[frames[a], frames[b]], worst=frames[w], value=round(val, 2),
                                      seen=any(D[k]["seen"] for k in ks), text=text))
            for lab, ks in cand["SKATE"].items():
                for a, b in runs(list(ks), nf(0.13)):
                    w = max((k for k in range(a, b + 1) if k in ks), key=lambda k: ks[k])
                    flags.append(dict(kind="SKATE", frames=[frames[a], frames[b]], worst=frames[w],
                                      value=round(ks[w] * UNIT * 100, 2), seen=any(D[k]["seen"] for k in range(a, b + 1) if D[k]),
                                      text=f"his {lab} slides {ks[w] * UNIT * 100:.1f} cm a frame on what it rests on"))
            for a, b in runs(air, nf(0.17), gap=0):
                ks = list(range(a, b + 1))
                t = np.array([k * DT for k in ks])
                cz = np.polyfit(t, com[ks, 2], 2)
                cx, cy = np.polyfit(t, com[ks, 0], 2), np.polyfit(t, com[ks, 1], 2)
                g_fit, side_a = -2 * cz[0] / G, 2 * math.hypot(cx[0], cy[0]) / G
                seen = any(D[k]["seen"] for k in ks)
                dur = (b - a + 1) * DT
                rise = (com[ks, 2].max() - com[ks, 2].min()) * UNIT * 100
                if g_fit < 0.7:
                    flags.append(dict(kind="FLOATY", frames=[frames[a], frames[b]], worst=frames[(a + b) // 2],
                                      value=round(g_fit, 2), seen=seen,
                                      text=f"{dur:.2f} s with nothing under him, coming down at {g_fit:.2f} g (real: 1 g)"
                                           + (f"; his centre of mass moves only {rise:.0f} cm: if he should be standing "
                                              f"or sitting, what holds him is more than 2.5 cm below him" if rise < 5 else "")))
                elif g_fit > 1.5:
                    flags.append(dict(kind="DROPS", frames=[frames[a], frames[b]], worst=frames[(a + b) // 2],
                                      value=round(g_fit, 2), seen=seen,
                                      text=f"{dur:.2f} s in the air coming down at {g_fit:.2f} g: faster than gravity"))
                if side_a > 0.3:
                    flags.append(dict(kind="STEERS", frames=[frames[a], frames[b]], worst=frames[(a + b) // 2],
                                      value=round(side_a, 2), seen=seen,
                                      text=f"changes course at {side_a:.2f} g in the air, where nothing can push him"))
        # ---- joints
        jc = {}
        rest = R["rest"]
        for k in live:
            J, F = D[k]["J"], D[k]["F"]
            for s, sname in (("L", "left"), ("R", "right")):
                # knee, from the joints alone (no bone roll): the way the kneecap points against the way the foot
                # points, both seen down the shin. Bent the right way they agree within a few tens of degrees;
                # bent backward they point opposite ways
                t, u = unit(J["knee" + s] - J["hip" + s]), unit(J["ankle" + s] - J["knee" + s])
                bend = ang(t, u)
                if bend > 160:
                    jc.setdefault((f"{sname} knee", "folds past its limit"), {})[k] = bend
                fp = J["ball" + s] - J["ankle" + s]
                fpp = fp - u * np.dot(fp, u)
                if bend > 10 and np.linalg.norm(fpp) > 0.5 * np.linalg.norm(fp):
                    kp = t - u
                    tw = ang(kp - u * np.dot(kp, u), fpp)
                    if tw > 120:
                        jc.setdefault((f"{sname} knee", "bends backward"), {})[k] = bend
                    elif tw > 70 and bend > 30:
                        jc.setdefault((f"{sname} knee", "points away from its foot"), {})[k] = tw
                # elbow: over-folding only. Which way is backward depends on the rig's bone roll, and this film's
                # animation bends MPFB's forearm about its Z while the rest pose bends it about X: judge a backward
                # elbow by eye on the sheet
                bend = ang(J["elbow" + s] - J["shoulder" + s], J["wrist" + s] - J["elbow" + s])
                if bend > 155:
                    jc.setdefault((f"{sname} elbow", "folds past its limit"), {})[k] = bend
                wr = ang(J["wrist" + s] - J["elbow" + s], J["knuckle" + s] - J["wrist" + s]) - rest["wrist"][0 if s == "L" else 1]
                if wr > 90:
                    jc.setdefault((f"{sname} wrist", "bends past its limit"), {})[k] = wr
                an = ang(J["ankle" + s] - J["knee" + s], J["ball" + s] - J["ankle" + s]) - rest["ankle"][0 if s == "L" else 1]
                if an > 45:
                    jc.setdefault((f"{sname} ankle", "bends up past its limit"), {})[k] = an
                if an < -65:
                    jc.setdefault((f"{sname} ankle", "points down past its limit"), {})[k] = -an
            cu = F["chest_u"]
            hf, cf = F["head_f"], F["chest_f"]
            yaw = ang(hf - cu * np.dot(hf, cu), cf - cu * np.dot(cf, cu))
            pitch = deg(math.asin(max(-1, min(1, float(np.dot(hf, cu))))))
            if yaw > 85:
                jc.setdefault(("neck", "turned past its limit"), {})[k] = yaw
            if abs(pitch) > 70:
                jc.setdefault(("neck", "tipped back past its limit" if pitch > 0 else "bent down past its limit"), {})[k] = abs(pitch)
            pu, pf = F["pelvis_u"], F["pelvis_f"]
            tw = ang(cf - pu * np.dot(cf, pu), pf - pu * np.dot(pf, pu))
            if tw > 55:
                jc.setdefault(("spine", "twisted past its limit"), {})[k] = tw
        for (jn, how), ks in jc.items():
            for a, b in runs(list(ks), 2):
                inr = [k for k in range(a, b + 1) if k in ks]
                w = max(inr, key=lambda k: ks[k])
                flags.append(dict(kind="JOINT", frames=[frames[a], frames[b]], worst=frames[w], value=round(ks[w], 1),
                                  seen=any(D[k]["seen"] for k in inr), text=f"his {jn} {how}: {ks[w]:.0f} degrees"))
        # ---- statue: nothing on the body moving 1.5 mm for 1 s
        W = nf(1.0)
        still = set()
        for a, b in runs(live, W, gap=0):
            K = np.array([D[k]["S"].reshape(-1, 3) for k in range(a, b + 1)])
            for s0 in range(0, len(K) - W + 1):
                seg = K[s0:s0 + W]
                if np.linalg.norm(seg.max(0) - seg.min(0), axis=1).max() < 0.0015 * M:
                    still |= set(range(a + s0, a + s0 + W))
        for a, b in runs(list(still), W, gap=0):
            flags.append(dict(kind="STATUE", frames=[frames[a], frames[b]], worst=frames[(a + b) // 2],
                              value=round((b - a + 1) * DT, 2), seen=any(D[k]["seen"] for k in range(a, b + 1)),
                              text=f"{(b - a + 1) * DT:.1f} s with no bone of his body moving 1.5 mm: no breath, no sway"))
        flags.sort(key=lambda x: (not x["seen"], x["frames"][0]))
        airt = sum(1 for k in live if not free and contacts[k] is not None and not contacts[k].get("hull")) * DT
        row = dict(shot=shot, character=n, frames=[f0, f1], free=free, air_s=round(airt, 2),
                   braced_s=round(braced_n * DT, 2), flags=flags)
        report["shots"].append(row)
        for x in flags:
            counts.setdefault(x["kind"], [0, 0])[0 if x["seen"] else 1] += 1
            if x["seen"]:
                worst_moments.append((x["kind"], n, x["worst"], R["pelvis"].name))
        head = f"{shot:5s} {n} f{f0}-{f1}" + ("  (free: joints and statue only)" if free else "") + \
            (f"  (braced on a wall {braced_n * DT:.1f} s: balance not judged there)" if braced_n else "")
        if not flags:
            print(f"   {head}: clean", flush=True)
        for x in flags:
            print(f"{'!!' if x['seen'] else '  '} {head}  {x['kind']:7s} f{x['frames'][0]}-{x['frames'][1]}: {x['text']}"
                  + ("" if x["seen"] else "  (hidden)"), flush=True)

seen_n = sum(v[0] for v in counts.values())
print(f"physics check: {len(report['shots'])} shot rows, {seen_n} flags in view ("
      + ", ".join(f"{k} {v[0]}" for k, v in sorted(counts.items()) if v[0]) + f"), "
      + f"{sum(v[1] for v in counts.values())} hidden", flush=True)
if worst_moments:
    pick = []
    for kind in dict.fromkeys(k for k, *_ in worst_moments):        # one moment per kind first, then the rest
        n, f, pel = next(x[1:] for x in worst_moments if x[0] == kind)
        pick.append(f"--at {n}:{pel}@{f}")
    for kind, n, f, pel in worst_moments:
        if len(pick) >= 8:
            break
        if f"--at {n}:{pel}@{f}" not in pick:
            pick.append(f"--at {n}:{pel}@{f}")
    print("look at them from every side: blender -b " + bpy.data.filepath + " --factory-startup -P "
          "$SKILL/scripts/interaction_check.py -- sheet physics_sheet.jpg " + " ".join(pick) + " --radius 1.1")
report["counts"] = counts
if out_json:
    with open(out_json, "w") as fh:
        json.dump(report, fh, indent=1, default=float)
    print("wrote", out_json)
