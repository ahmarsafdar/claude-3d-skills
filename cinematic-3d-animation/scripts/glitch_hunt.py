"""Hunts the glitches that stills and the other checks let through, on the built scene, before the review in Blender
and again before the render. The user's rule (2026-11-17), after 12 screenshots of the delivered cave film: "find
this type of glitch before the render before anything start." Every shot comes from the timeline markers; every
character the shot camera sees is tested on sampled frames, and every object in view is looked at:

  GEAR      worn gear through its wearer: arms inside side tanks, a sleeve through a harness
  PEOPLE    one character through another: an arm through a neighbour's shoulder, rescuers' arms merging
  PROP      a body through a prop: fingers through a handle, a hand inside a stretcher rail
  SET       a body inside the set: knees through a ledge, a hip inside a rock
  BURIED    a character in frame who is mostly inside the set and almost unseen: the cave film's boy rode under
            the slope while his stretcher went up empty
  GAP       pieces that should meet but don't: worn or strapped-on gear off its wearer (a handle 10 cm off a boy's
            back, held in the air), a rope's pieces ending short of each other, straps floating off a stretcher, a
            part of one mesh hanging a few cm from the rest, a prop hovering over what it should rest on
  INSIDE    the camera sees the inside of something: a hole in a neck, an open collar with nothing in it, the lens
            cutting into a body. Found with Workbench renders of every object in its own colour, backfaces culled
            and not: where they differ, the first thing the camera meets is the back of a surface
  VOID      the empty world shows below the horizon: a hole in the ground, the end of a road, the edge of a set
  NEARCLIP  the camera's near plane cuts a character or a prop
  SHADOW    two suns cast shadows: two sun lamps, or a sun lamp plus the world's HDRI sun (EEVEE's world sun,
            use_sun_shadow, when the HDRI peaks over its threshold): doubled shadows
  PLAIN     a placeholder: a box or a plane with 12 faces or fewer filling 1 % of the frame or more
  NOMAT     an object with no material: it renders in the default grey
  FLIPPED   (listed, not a fault) an object the camera sees only from behind its faces: flipped normals

Water, fog and glass are never counted as solids a body passes through.

"!!" marks a fault the shot camera sees. Then it renders a sheet per shot, OUT/sheets/<shot>.jpg, all through the
shot camera in solid shading: the shot at its first, middle and last frame, the head and shoulders of its 4 biggest
characters, and a close crop of every "!!" flag, labelled. Look at every sheet against the glitch checklist in
references/quality-rules.md ("Glitches to catch before the render"): faces that fit the line (not one frozen open
mouth on everyone), stray hair, a carrier holding the person it should, crude placeholder props, identical clones.

    blender -b scene.blend --factory-startup -P glitch_hunt.py -- OUT_DIR [--shots C03,C28] [--plan shots.json]
        [--step 8] [--res 360] [--no-sheets] [--no-renders]

  --plan        a JSON list (or {"shots": [...]}) with id and f0/f1 (or start/end, or frames [a, b]): the shots' own
                spans. Use it when a film is split over scene files: a scene's last shot otherwise runs on to the
                scene's end.
  --step        test every Nth frame of a shot (8), plus its first, middle and last.
  --res         the short side of the ID renders and the sheet tiles (360).
  --no-sheets   skip the sheets; --no-renders also skips INSIDE, VOID, PLAIN and NOMAT (geometry only).

Writes OUT_DIR/glitches.json (every flag: shot, frames, worst frame, kind, who, what, size, how often seen) and prints
one line per flag. Fix every "!!" in the scene or the build script and run it again; a flag left on purpose goes in
the report. Nothing is saved: run it on the built .blend.

How it decides: a body counts as inside something when its vertices sit behind that thing's surface, seen from the
side the camera is on (so open sets and flipped normals read right), and the two surfaces cross. Thresholds: GEAR and
PEOPLE 2.5 cm deep with 10 vertices, PROP 1.5 cm with 6, SET 4 cm with 10; BURIED 35 % of a character 3 cm or more
inside the set with under 5 % of his sampled points visible; GAP 0.4-10 cm wide, 1.5 px or more on screen at the
final size, with nothing in front; INSIDE a blob of 0.02 % of the frame (25 px of the ID render at least); VOID
0.05 % of the frame looking 2 degrees or more below the horizon.
"""
import bpy, json, math, os, re, subprocess, sys, tempfile, time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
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
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
vl = bpy.context.view_layer
STEP = max(1, int(opts.get("step", 8)))
RES = int(opts.get("res", 360))
WANT = {s.strip() for s in str(opts.get("shots", "")).split(",") if s.strip()}
RENDERS = not opts.get("no-renders")
SHEETS = RENDERS and not opts.get("no-sheets")
T_START = time.time()

TH = dict(GEAR=0.025, PEOPLE=0.025, PROP=0.015, SET=0.04)
NMIN = dict(GEAR=10, PEOPLE=10, PROP=6, SET=10)
MIN_CROSS = 4
BURY_FRAC, BURY_DEPTH, BURY_SEEN = 0.35, 0.03, 0.05
GAP_MIN, GAP_MAX, GAP_PX = 0.004, 0.10, 1.5
GEAR_GAP_MAX = 0.20
QUIET = re.compile(r"eye|brow|lash|hair|groom|teeth|tooth|tongue|iris|cornea|pupil|tear", re.I)
GEOM = ("MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES")
WORLD_ID = (255 << 16) | 255

# ------------------------------------------------------------------------------------------------ shots
marks = sorted(((m.frame, m.name, m.camera) for m in sc.timeline_markers if m.camera), key=lambda t: t[0])
if not marks:
    sys.exit("glitch_hunt: no timeline markers bound to cameras (the skill's Cam<shot> setup)")
plan = {}
if "plan" in opts:
    data = json.load(open(opts["plan"]))
    for r in (data.get("shots", []) if isinstance(data, dict) else data):
        if not isinstance(r, dict):
            continue
        sid = r.get("id") or r.get("shot") or r.get("name")
        a, b = r.get("f0", r.get("start")), r.get("f1", r.get("end"))
        if (a is None or b is None) and r.get("frames"):
            a, b = r["frames"][:2]
        if sid and a is not None and b is not None:
            plan[str(sid)] = (int(a), int(b))
SHOTS = []
for k, (f, name, cam) in enumerate(marks):
    end = marks[k + 1][0] - 1 if k + 1 < len(marks) else sc.frame_end
    a, b = plan.get(name, (f, end))
    if (not WANT or name in WANT) and b >= a:
        SHOTS.append(dict(id=name, f0=a, f1=b, cam=cam))
if not SHOTS:
    sys.exit(f"glitch_hunt: no shots match {sorted(WANT)}")

# ------------------------------------------------------------------------------------------------ objects
excluded = set()


def _walk(lc, off=False):
    off = off or lc.exclude or lc.collection.hide_render
    if off:
        excluded.add(lc.collection.name)
    for c in lc.children:
        _walk(c, off)


_walk(vl.layer_collection)


def renders(o):
    if o.hide_render or not getattr(o, "visible_camera", True):
        return False
    v = o.get("vis")
    if v is not None:
        try:
            if float(v) <= 0.05:
                return False
        except (TypeError, ValueError):
            pass
    if o.type != "LIGHT" and abs(o.matrix_world.determinant()) < 1e-12:
        return False                    # scaled to nothing for the shot (a hard hat taken off to sleep): nothing renders
    cols = o.users_collection
    return not cols or any(c.name not in excluded for c in cols)


_vol = {}


def volume_only(o):
    if o.name not in _vol:
        res = o.type == "VOLUME"
        mats = [s.material for s in getattr(o, "material_slots", []) if s.material]
        if not res and mats:
            res = True
            for m in mats:
                nt = m.node_tree
                outs = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"] if nt else []
                out = next((n for n in outs if n.is_active_output), outs[0] if outs else None)
                surf = out.inputs.get("Surface") if out else None
                vol = out.inputs.get("Volume") if out else None
                if out is None or (surf and surf.is_linked) or not (vol and vol.is_linked):
                    res = False
                    break
        _vol[o.name] = res
    return _vol[o.name]


def is_sheet(o):
    d = sorted(o.dimensions)
    return d[2] > 0 and d[0] < max(0.004, 0.01 * d[2])


LIQUID = re.compile(r"water|ocean|\bsea\b|liquid|murk|fog|mist|smoke|cloud|steam|splash|foam|bubble", re.I)
# thin double-sided foliage shows the back of half its blades by design (Zama's grass field: every grassy shot came
# up INSIDE at 0.04-2 % of the frame); not a hole in anything
FOLIAGE = re.compile(r"grass", re.I)
GLASS = re.compile(r"glass", re.I)
_pass = {}


def passable(o, glass=True):
    """Water, fog (and glass) a body may be in or behind: never counted as a solid he passes through."""
    if o.name not in _pass:
        names = [o.name] + [s.material.name for s in getattr(o, "material_slots", []) if s.material]
        _pass[o.name] = (any(LIQUID.search(n) for n in names), any(GLASS.search(n) for n in names))
    liquid, gl = _pass[o.name]
    return liquid or (glass and gl)


def static(o):
    """True when the object's world geometry can't change over time (its geometry is cached once)."""
    x = o
    while x is not None:
        ad = x.animation_data
        if (ad and (ad.action or len(ad.drivers))) or len(x.constraints) or x.parent_type in ("BONE", "ARMATURE"):
            return False
        if x.type == "MESH" and x.data.shape_keys and x.data.shape_keys.animation_data:
            return False
        for md in getattr(x, "modifiers", []):
            if md.type in ("ARMATURE", "CLOTH", "SOFT_BODY", "OCEAN", "WAVE", "DYNAMIC_PAINT", "FLUID", "HOOK",
                           "MESH_CACHE", "MESH_SEQUENCE_CACHE", "SURFACE_DEFORM", "MESH_DEFORM", "LATTICE",
                           "SHRINKWRAP", "NODES"):
                return False
        x = x.parent
    return True


rigs = [o for o in sc.objects if o.type == "ARMATURE"]
deform_of = {}
for o in sc.objects:
    if o.type == "MESH":
        for md in o.modifiers:
            if md.type == "ARMATURE" and md.object is not None and md.object.type == "ARMATURE":
                deform_of[o.name] = md.object.name
                break
ACTORS = {}
for r in rigs:
    deform = [bpy.data.objects[n] for n, rn in deform_of.items() if rn == r.name]
    if not deform:
        continue
    gear = [c for c in r.children_recursive if c.type in GEOM and c.name not in deform_of]
    ACTORS[r.name] = dict(rig=r, deform=[d for d in deform if not QUIET.search(d.name)],
                          gear=[g for g in gear if not QUIET.search(g.name) and g.type != "CURVES"],
                          all={o.name for o in deform + gear})
OWNER = {n: an for an, A in ACTORS.items() for n in A["all"]}
GEOMOBJ = [o for o in sc.objects if o.type in GEOM]
SOLID = [o for o in GEOMOBJ if not volume_only(o) and o.type != "CURVES"]
STATIC = {o.name for o in SOLID if o.name not in OWNER and static(o)}
print(f"glitch hunt: {len(SHOTS)} shot(s), {len(ACTORS)} characters, {len(SOLID)} solid objects "
      f"({len(STATIC)} static)", flush=True)

PARTS = (("hand", r"wrist|hand|finger|thumb|metacarpal|palm|index|middle|ring|pinky"),
         ("forearm", r"lowerarm|forearm"), ("upper arm", r"upperarm|upper_arm"),
         ("shoulder", r"shoulder|clavicle"), ("thigh", r"upperleg|thigh"), ("shin", r"lowerleg|shin|calf"),
         ("foot", r"foot|toe|ball|heel"), ("head", r"head|jaw|neck|eye|lip|cheek|brow|nose|ear|oris|levator|tongue"),
         ("torso", r"spine|chest|pelvis|hip|root|breast|belly|torso"))


def coarse(name):
    side = "left " if re.search(r"(\.|_)(l|left)$|^left|\.L$", name, re.I) else \
        "right " if re.search(r"(\.|_)(r|right)$|^right|\.R$", name, re.I) else ""
    for label_, rx in PARTS:
        if re.search(rx, name, re.I):
            return side + label_
    return name


# ------------------------------------------------------------------------------------------------ geometry
class Geo:
    __slots__ = ("names", "co", "tv", "vobj", "lo", "hi", "_bvh")

    def __init__(self, names, co, tv, vobj):
        self.names, self.co, self.tv, self.vobj = names, co, tv, vobj
        self.lo, self.hi = co.min(0), co.max(0)
        self._bvh = None

    def bvh(self):
        if self._bvh is None:
            self._bvh = BVHTree.FromPolygons(self.co.tolist(), self.tv.tolist())
        return self._bvh


_frame_cache, _static_cache = {}, {}


def geom(o, dg):
    """The object's evaluated triangles in world space (None when it has none)."""
    cache = _static_cache if o.name in STATIC else _frame_cache
    if o.name in cache:
        return cache[o.name]
    g = None
    oe = o.evaluated_get(dg)
    try:
        me = oe.to_mesh()
    except RuntimeError:
        me = None
    if me is not None:
        try:
            n = len(me.vertices)
            if n >= 3 and len(me.polygons):
                co = np.empty(n * 3)
                me.vertices.foreach_get("co", co)
                M = np.array(oe.matrix_world)
                co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
                me.calc_loop_triangles()
                tv = np.empty(len(me.loop_triangles) * 3, np.int32)
                me.loop_triangles.foreach_get("vertices", tv)
                g = Geo([o.name], co, tv.reshape(-1, 3), np.zeros(n, np.int32))
        finally:
            oe.to_mesh_clear()
    cache[o.name] = g
    return g


def merged(gs):
    gs = [g for g in gs if g is not None]
    if not gs:
        return None
    if len(gs) == 1:
        return gs[0]
    co, tv, vobj, names, off = [], [], [], [], 0
    for g in gs:
        co.append(g.co)
        tv.append(g.tv + off)
        vobj.append(g.vobj + len(names))
        names += g.names
        off += len(g.co)
    return Geo(names, np.concatenate(co), np.concatenate(tv), np.concatenate(vobj))


_labels = {}


def part_of(obj_name, vi, dg):
    """The body part a vertex of a deformed mesh belongs to ("left forearm"), from its strongest vertex group."""
    o = bpy.data.objects.get(obj_name)
    if o is None or o.name not in deform_of:
        return obj_name
    if obj_name not in _labels:
        rig = bpy.data.objects[deform_of[o.name]]
        bones = {b.name for b in rig.data.bones if b.use_deform}
        names = {g.index: g.name for g in o.vertex_groups}
        oe = o.evaluated_get(dg)
        lab = []
        try:
            me = oe.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
            for v in me.vertices:
                best, w = None, 0.0
                for gg in v.groups:
                    nm = names.get(gg.group)
                    if nm in bones and gg.weight > w:
                        best, w = nm, gg.weight
                lab.append(best)
        finally:
            oe.to_mesh_clear()
        _labels[obj_name] = lab
    lab = _labels[obj_name]
    return coarse(lab[vi]) if 0 <= vi < len(lab) and lab[vi] else obj_name


def projector(cam, dg):
    r = sc.render
    P = cam.calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y, scale_x=r.pixel_aspect_x,
                               scale_y=r.pixel_aspect_y)
    M = np.array(P @ cam.matrix_world.inverted())

    def proj(pts):
        h = np.c_[np.asarray(pts, float).reshape(-1, 3), np.ones(len(pts))] @ M.T
        w = h[:, 3]
        ws = np.where(np.abs(w) < 1e-9, 1e-9, w)
        return np.stack([(h[:, 0] / ws + 1) / 2, (h[:, 1] / ws + 1) / 2, w], 1)
    return proj


def in_view(o, proj):
    p = proj(np.array([tuple(o.matrix_world @ Vector(c)) for c in o.bound_box]))
    if (p[:, 2] <= 0).all():
        return False
    if (p[:, 2] <= 0).any():
        return True
    return not (p[:, 0].max() < 0 or p[:, 0].min() > 1 or p[:, 1].max() < 0 or p[:, 1].min() > 1)


RAYSKIP = set()


def ray_skip_update():
    """What a camera ray passes through: fog and murk boxes (volume-only), and whatever doesn't render now."""
    RAYSKIP.clear()
    RAYSKIP.update(o.name for o in GEOMOBJ if volume_only(o) or not renders(o))


def cast(dg, origin, d, dist):
    """The first rendered surface along a ray: (hit, location, object name). Murk boxes are passed through."""
    o, left = origin.copy(), dist
    for _ in range(24):
        hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, o, d, distance=left)
        if not hit:
            return False, None, None
        name = getattr(getattr(ob, "original", ob), "name", "")
        if name not in RAYSKIP:
            return True, loc, name
        step = (loc - o).length + 1e-4
        o, left = loc + d * 1e-4, left - step
        if left <= 0:
            break
    return False, None, None


def seen(cam, dg, pts, proj):
    """How many of the points the camera sees (in the frame, nothing in front), and the first one's place."""
    cp, n, xy = cam.matrix_world.translation, 0, None
    for p in pts:
        p = Vector(tuple(p))
        v = proj(np.array([tuple(p)]))[0]
        if v[2] <= 0 or not (0 <= v[0] <= 1 and 0 <= v[1] <= 1):
            continue
        d = p - cp
        hit, loc, _ = cast(dg, cp, d.normalized(), d.length + 0.05)
        if hit and (loc - p).length < 0.03:
            n += 1
            xy = xy or (float(v[0]), float(v[1]))
    return n, xy


def visible_fraction(D, cam, dg, proj):
    """Of up to 40 of a character's points in the frame, the share the camera sees (and how many were in frame)."""
    p = proj(D.co)
    inside = np.nonzero((p[:, 2] > 0) & (p[:, 0] >= 0) & (p[:, 0] <= 1) & (p[:, 1] >= 0) & (p[:, 1] <= 1))[0]
    if not len(inside):
        return 0, 0.0
    pick = inside[np.linspace(0, len(inside) - 1, min(40, len(inside))).astype(int)]
    n, _ = seen(cam, dg, D.co[pick], proj)
    return len(pick), n / len(pick)


def gap_visible(cam, dg, p, q, proj, names=(), radius=0.0):
    """A gap shows when its two sides are apart on screen and the camera's ray to its middle meets either side, the
    gap itself, or what lies behind it: not something else in front. A rope end is measured from its surface."""
    p, q = Vector(p), Vector(q)
    if radius and (q - p).length > radius:
        p = p + (q - p).normalized() * radius
    m = (p + q) / 2
    pp = proj(np.array([tuple(p), tuple(q), tuple(m)]))
    if (pp[:, 2] <= 0).any() or not (0 <= pp[2, 0] <= 1 and 0 <= pp[2, 1] <= 1):
        return False, 0.0, None
    px = math.hypot((pp[0, 0] - pp[1, 0]) * sc.render.resolution_x, (pp[0, 1] - pp[1, 1]) * sc.render.resolution_y)
    cp = cam.matrix_world.translation
    d = m - cp
    hit, loc, src = cast(dg, cp, d.normalized(), d.length + 0.05)
    clear = not hit or src in names or (loc - m).length < 0.03 or (loc - cp).length > d.length - 0.02
    return clear, px, (float(pp[2, 0]), float(pp[2, 1]))


# ------------------------------------------------------------------------------------------------ CLIP
def measure(A, B, cam_p, reach=0.6):
    """How deep A's vertices go inside B, and where the two surfaces cross. The side of B the camera is on counts as
    outside, so an open set (a terrain, a cave shell) and flipped normals both read right."""
    lo, hi = np.maximum(A.lo, B.lo) - 0.01, np.minimum(A.hi, B.hi) + 0.01
    if (lo > hi).any():
        return None
    sel = np.nonzero(np.all((A.co >= lo) & (A.co <= hi), axis=1))[0]
    if not len(sel):
        return None
    in_box = len(sel)
    if len(sel) > 2500:
        sel = sel[np.linspace(0, len(sel) - 1, 2500).astype(int)]
    bvh = B.bvh()
    q, nq, *_ = bvh.find_nearest(cam_p)
    orient = 1.0 if q is None or (cam_p - q).dot(nq) >= 0 else -1.0
    depth = np.zeros(len(sel))
    for k, vi in enumerate(sel):
        p = Vector(A.co[vi])
        loc, nrm, idx, dist = bvh.find_nearest(p, reach)
        if loc is not None and (p - loc).dot(nrm) * orient < -0.002:
            depth[k] = dist
    if not (depth > 0.005).any():
        return None
    pairs = A.bvh().overlap(bvh)
    k = int(depth.argmax())
    if pairs:
        tris = [a for a, _ in pairs]
        tris = tris[::max(1, len(tris) // 12)][:12]
        entry = [A.co[A.tv[t]].mean(0) for t in tris]
    else:
        entry = [A.co[sel[k]]]
    frac = float((depth >= BURY_DEPTH).mean()) * in_box / len(A.co)
    return dict(depth=float(depth[k]), n=int(round((depth > 0.01).sum() * in_box / len(sel))), deepest=int(sel[k]),
                frac=frac, cross=len(pairs), entry=entry)


def clip_frame(f, cam, dg, proj, view_objs, out):
    cam_p = cam.matrix_world.translation
    acts = []
    for an, A in ACTORS.items():
        ms = [m for m in A["deform"] if m.name in view_objs]
        if not ms:
            continue
        D = merged([geom(m, dg) for m in ms])
        if D is None:
            continue
        gear = [g for g in A["gear"] if g.name in view_objs]
        acts.append((an, A, D, gear))
    others = [o for o in view_objs.values() if o.name not in OWNER and not is_sheet(o) and o.type != "FONT"
              and not passable(o)]

    def add(kind, an, other, res, D):
        if kind != "SET" and res["cross"] < MIN_CROSS:
            return                                     # a cavity (a head under a helmet), not a crossing
        buried = False
        if kind == "SET" and res["frac"] >= BURY_FRAC:
            n_in, vis = visible_fraction(D, cam, dg, proj)
            buried = n_in >= 5 and vis < BURY_SEEN
        if kind == "SET" and not buried and res["cross"] < MIN_CROSS:
            return
        vo = int(D.vobj[res["deepest"]])
        local = res["deepest"] - int(np.nonzero(D.vobj == vo)[0][0])
        part = part_of(D.names[vo], local, dg)
        n_seen, xy = seen(cam, dg, res["entry"], proj)
        if buried and xy is None:
            pc = proj(D.co[[res["deepest"]]])[0]
            xy = (float(min(max(pc[0], 0), 1)), float(min(max(pc[1], 0), 1)))
        out.append(dict(kind="BURIED" if buried else kind, frame=f, who=an, what=other, part=part,
                        depth_cm=round(res["depth"] * 100, 1), verts=res["n"], cross=res["cross"],
                        inside_pct=round(res["frac"] * 100, 1), seen=n_seen, xy=xy))

    for k, (an, A, D, gear) in enumerate(acts):
        for g in gear:                                            # worn gear against its wearer
            G = geom(g, dg)
            if G is not None:
                res = measure(D, G, cam_p)
                if res and res["depth"] >= 0.01:
                    add("GEAR", an, g.name, res, D)
        for bn, B, DB, gearB in acts[k + 1:]:                     # people against people
            if (D.lo > DB.hi + 0.01).any() or (DB.lo > D.hi + 0.01).any():
                continue
            r1 = measure(D, merged([DB] + [geom(g, dg) for g in gearB]), cam_p)
            r2 = measure(DB, merged([D] + [geom(g, dg) for g in gear]), cam_p)
            if r1 and (not r2 or r1["depth"] >= r2["depth"]):
                if r1["depth"] >= 0.01:
                    add("PEOPLE", an, bn, r1, D)
            elif r2 and r2["depth"] >= 0.01:
                add("PEOPLE", bn, an, r2, DB)
        for o in others:                                          # props and the set
            G = geom(o, dg)
            if G is None or (D.lo > G.hi + 0.01).any() or (G.lo > D.hi + 0.01).any():
                continue
            big = max(o.dimensions) > 3.0
            res = measure(D, G, cam_p, reach=2.0 if big else 0.6)
            if res and res["depth"] >= 0.01:
                add("SET" if big else "PROP", an, o.name, res, D)


def near_clip(f, cam, dg, proj, view_objs, out):
    cs = cam.data.clip_start
    for o in view_objs.values():
        if o.name not in OWNER and max(o.dimensions) > 3.0:
            continue
        G = geom(o, dg)
        if G is None:
            continue
        p = proj(G.co)
        bad = (p[:, 2] > 0) & (p[:, 2] < cs) & (p[:, 0] >= 0) & (p[:, 0] <= 1) & (p[:, 1] >= 0) & (p[:, 1] <= 1)
        if bad.sum() >= 3:
            j = int(np.nonzero(bad)[0][0])
            out.append(dict(kind="NEARCLIP", frame=f, who=OWNER.get(o.name, ""), what=o.name, verts=int(bad.sum()),
                            seen=1, xy=(float(p[j, 0]), float(p[j, 1]))))


# ------------------------------------------------------------------------------------------------ GAP
def surface_gap(G1, G2, reach=None):
    """The narrowest gap between two surfaces (sampled both ways), and the two closest points."""
    reach = reach or GAP_MAX
    best = (1e9, None, None)
    for A, B in ((G1, G2), (G2, G1)):
        lo, hi = B.lo - reach, B.hi + reach
        sel = np.nonzero(np.all((A.co >= lo) & (A.co <= hi), axis=1))[0]
        if not len(sel):
            continue
        sel = sel[np.linspace(0, len(sel) - 1, min(len(sel), 600)).astype(int)]
        bvh = B.bvh()
        for vi in sel:
            p = Vector(A.co[vi])
            loc, nrm, idx, dist = bvh.find_nearest(p, reach + 0.01)
            if loc is not None and dist < best[0]:
                best = (dist, tuple(p), tuple(loc))
    return best


_parts = {}


def components(G, name=None):
    """Loose parts of one mesh: a part label per vertex (minimum-label spreading with pointer jumping; cached for
    static objects)."""
    if name is not None and name in _parts and len(_parts[name]) == len(G.co):
        return _parts[name]
    lab = np.arange(len(G.co))
    e = np.concatenate([G.tv[:, [0, 1]], G.tv[:, [1, 2]], G.tv[:, [0, 2]]])
    a, b = e[:, 0], e[:, 1]
    for _ in range(200):
        m = np.minimum(lab[a], lab[b])
        new = lab.copy()
        np.minimum.at(new, a, m)
        np.minimum.at(new, b, m)
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    lab = np.unique(lab, return_inverse=True)[1]
    if name is not None and name in STATIC:
        _parts[name] = lab
    return lab


def near(A, B, pad=GAP_MAX):
    return not ((A.lo > B.hi + pad).any() or (B.lo > A.hi + pad).any())


def nearest_support(P, own, supports, geo, reach=None):
    """The narrowest gap from piece P to anything else in view, nearest boxes first; stops once it touches."""
    reach = reach or GAP_MAX
    best = (1e9, None, None, None)
    order = sorted((s for s in supports if s not in own and near(P, geo[s], reach)),
                   key=lambda s: float(np.maximum(np.maximum(geo[s].lo - P.hi, P.lo - geo[s].hi), 0).max()))
    for s in order:
        d = surface_gap(P, geo[s], reach)
        if d[0] < best[0]:
            best = (d[0], s, d[1], d[2])
        if best[0] < GAP_MIN:
            break
    return best


def is_rope(o):
    return o.type == "CURVE" and (o.data.bevel_depth > 0 or o.data.bevel_object is not None)


FOLLOW = ("CHILD_OF", "COPY_TRANSFORMS", "COPY_LOCATION", "ARMATURE")


_home = {}


def home_of(o):
    """The character a piece belongs to: a rig up its parent chain, or a rig its constraints follow. Worn and
    strapped-on gear must touch him (his body, his clothes or his other gear), whatever else it touches."""
    if o.name in _home:
        return _home[o.name]
    res, x = OWNER.get(o.name), o
    while res is None and x is not None:
        if x.name in ACTORS:
            res = x.name
            break
        for c in getattr(x, "constraints", []):
            t = getattr(c, "target", None)
            if c.type in FOLLOW and t is not None and t.name in ACTORS and getattr(c, "influence", 1.0) > 0.5:
                res = t.name
                break
        x = x.parent
    _home[o.name] = res
    return res


def gap_check(f, cam, dg, proj, view_objs, out, done):
    """A piece floats when the narrowest gap to everything else is 0.4-10 cm: it touches nothing it should hang on.
    Pieces are props and worn gear under 3 m, and each loose part of one; rope ends must meet another rope piece."""
    every = [o for o in view_objs.values() if o.type in ("MESH", "CURVE", "SURFACE") and not QUIET.search(o.name)]
    geo = {o.name: geom(o, dg) for o in every}
    every = [o for o in every if geo[o.name] is not None]
    supports = [o.name for o in every]
    pieces = [o for o in every if o.name not in deform_of and max(o.dimensions) < 3.0 and not is_sheet(o)
              and not passable(o, glass=False)]

    def flag(what, other, d, p, q, note="", radius=0.0):
        key = (what, note or other)
        if key in done:
            return
        vis, px, xy = gap_visible(cam, dg, p, q, proj, {what, other}, radius)
        done.add(key)
        out.append(dict(kind="GAP", frame=f, who=OWNER.get(what, ""), what=what + note, other=other,
                        gap_cm=round(d * 100, 1), px=round(px, 1), seen=int(vis and px >= GAP_PX), xy=xy))

    for o in pieces:                                          # gear must touch the one who wears or carries it
        home = home_of(o)
        if home is None:
            continue
        mine = [n for n in supports if n != o.name and (n in ACTORS[home]["all"] or home_of(view_objs[n]) == home)]
        if not mine:
            continue
        best = nearest_support(geo[o.name], {o.name}, mine, geo, reach=GEAR_GAP_MAX)
        if GAP_MIN <= best[0] <= GEAR_GAP_MAX:
            flag(o.name, best[1], best[0], best[2], best[3], f" (worn by {home}, off him)")
    for o in pieces:
        G = geo[o.name]
        parts = []
        if o.type == "MESH" and 8 <= len(G.co) <= 30000:          # its loose parts, each on its own
            lab = components(G, o.name)
            nc = int(lab.max()) + 1
            if 2 <= nc <= 80:
                for c in range(nc):
                    idx = np.nonzero(lab == c)[0]
                    tmask = np.isin(G.tv[:, 0], idx)
                    if len(idx) >= 4 and tmask.any():
                        parts.append(Geo([o.name], G.co[idx], np.searchsorted(idx, G.tv[tmask]),
                                         np.zeros(len(idx), np.int32)))
        if parts:
            for x, P in enumerate(parts):
                best = (1e9, None, None, None)
                for y, Q in enumerate(parts):
                    if x != y and near(P, Q):
                        d = surface_gap(P, Q)
                        if d[0] < best[0]:
                            best = (d[0], f"the rest of {o.name}", d[1], d[2])
                if best[0] >= GAP_MIN:
                    b2 = nearest_support(P, {o.name}, supports, geo)
                    best = b2 if b2[0] < best[0] else best
                if GAP_MIN <= best[0] <= GAP_MAX:
                    flag(o.name, best[1], best[0], best[2], best[3], " (a loose part)")
                    break
        elif home_of(o) is None:                              # gear was judged against its wearer above
            best = nearest_support(G, {o.name}, supports, geo)
            if GAP_MIN <= best[0] <= GAP_MAX:
                flag(o.name, best[1], best[0], best[2], best[3])
    ropes = [o for o in every if is_rope(o)]
    for o in ropes:                                           # rope ends must meet another rope piece
        radius = o.data.bevel_depth * max(o.matrix_world.to_scale())
        for sp in o.data.splines:
            if sp.use_cyclic_u:
                continue
            pts = sp.bezier_points if sp.type == "BEZIER" else sp.points
            if len(pts) < 2:
                continue
            for end in (pts[0], pts[-1]):
                p = o.matrix_world @ Vector(tuple(end.co)[:3])
                pa = np.array(tuple(p))
                best = (1e9, None, None)
                for other in ropes:
                    if other is o:
                        continue
                    G = geo[other.name]
                    if (G.lo - GAP_MAX - radius > pa).any() or (G.hi + GAP_MAX + radius < pa).any():
                        continue
                    loc, nrm, idx, dist = G.bvh().find_nearest(p, GAP_MAX + radius + 0.01)
                    if loc is not None and dist - radius < best[0]:
                        best = (dist - radius, other.name, tuple(loc))
                if GAP_MIN <= best[0] <= GAP_MAX:
                    flag(o.name, best[1], best[0], tuple(p), best[2], " (a rope end)", radius)


# ------------------------------------------------------------------------------------------------ renders
ID_OF, NAME_OF = {}, {}
_saved_res = (sc.render.resolution_x, sc.render.resolution_y)
ENGINE = sc.render.engine                     # the film's own engine: the renders below switch to Workbench


def setup_ids():
    for k, o in enumerate(GEOMOBJ, start=1):
        o.color = (((k >> 16) & 255) / 255.0, ((k >> 8) & 255) / 255.0, (k & 255) / 255.0, 1.0)
        ID_OF[o.name], NAME_OF[k] = k, o.name
    for o in GEOMOBJ:                  # mist and fog boxes would render as solid blocks in Workbench
        if volume_only(o):
            o.animation_data_clear()
            o.hide_render = True


_img_mean = {}


def image_mean(img):
    if img.name not in _img_mean:
        c = None
        try:
            if 0 < max(img.size) <= 4096:
                t = img.copy()
                t.scale(16, 16)
                px = np.empty(16 * 16 * 4, np.float32)
                t.pixels.foreach_get(px)
                bpy.data.images.remove(t)
                c = tuple(px.reshape(-1, 4)[:, :3].mean(0).tolist())
        except Exception:
            c = None
        _img_mean[img.name] = c
    return _img_mean[img.name]


def colour_of(sock, depth=0):
    """A plain colour for a shader input: its value, an image's mean, a ramp's middle, or its inputs' mean."""
    if not sock.is_linked:
        v = sock.default_value
        return (v[0], v[1], v[2]) if hasattr(v, "__len__") and len(v) >= 3 else None
    if depth > 4:
        return None
    n = sock.links[0].from_node
    if n.type == "TEX_IMAGE":
        return image_mean(n.image) if n.image else None
    if n.type == "VALTORGB":
        e = n.color_ramp.elements
        c = e[len(e) // 2].color
        return (c[0], c[1], c[2])
    if n.type == "RGB":
        v = n.outputs[0].default_value
        return (v[0], v[1], v[2])
    cols = [c for c in (colour_of(s, depth + 1) for s in n.inputs if s.type == "RGBA") if c is not None]
    return tuple(np.mean(cols, 0).tolist()) if cols else None


def _bsdf(nt, depth=0):
    for n in nt.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    for n in nt.nodes:
        if depth < 2 and n.type == "GROUP" and n.node_tree:
            b = _bsdf(n.node_tree, depth + 1)
            if b:
                return b
    return None


COLOUR_MAP = re.compile(r"diff|albedo|base.?col|colou?r|skin|_col\b|_d\b", re.I)
NOT_COLOUR = re.compile(r"normal|nrm|rough|spec|bump|disp|height|_ao|occlusion|metal|opacity|alpha|mask|gloss", re.I)


def colour_image(nt, depth=0):
    """An image in the material that looks like its colour map (skin, albedo, diffuse), searched into groups."""
    for n in nt.nodes:
        if n.type == "TEX_IMAGE" and n.image and COLOUR_MAP.search(n.image.name + " " + n.label) and \
                not NOT_COLOUR.search(n.image.name + " " + n.label):
            return n.image
    for n in nt.nodes:
        if depth < 2 and n.type == "GROUP" and n.node_tree:
            img = colour_image(n.node_tree, depth + 1)
            if img:
                return img
    return None


def viewport_colours():
    """Workbench shows a material's viewport colour: take it from the colour map or the shader's base colour (in
    memory only, never saved)."""
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        img = colour_image(m.node_tree)
        c = image_mean(img) if img is not None else None
        if c is None:
            bsdf = _bsdf(m.node_tree)
            inp = bsdf.inputs.get("Base Color") if bsdf else None
            c = colour_of(inp) if inp is not None else None
        if c is not None:
            m.diffuse_color = (c[0], c[1], c[2], 1.0)


def render_setup(mode):
    r = sc.render
    r.engine = "BLENDER_WORKBENCH"
    r.use_compositing = r.use_sequencer = False
    r.film_transparent = False
    r.use_motion_blur = False
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = "IMAGE"
    sh = sc.display.shading
    sh.show_xray = False
    sh.use_dof = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new("GH_world")
    vs = sc.view_settings
    vs.view_transform, vs.look, vs.exposure, vs.gamma = "Standard", "None", 0.0, 1.0
    if mode == "id":
        sh.light, sh.color_type = "FLAT", "OBJECT"
        for attr in ("show_cavity", "show_shadows", "show_object_outline", "show_specular_highlight"):
            if hasattr(sh, attr):
                setattr(sh, attr, False)
        sc.display.render_aa = "OFF"
        sc.world.color = (1.0, 0.0, 1.0)
        r.image_settings.file_format = "OPEN_EXR"
        r.image_settings.color_depth = "32"
        r.use_stamp = False
    else:
        sh.light, sh.color_type = "STUDIO", "MATERIAL"
        sh.show_cavity, sh.show_shadows, sh.show_specular_highlight = True, True, True
        sh.show_object_outline = False
        sh.show_backface_culling = False
        sc.display.render_aa = "8"
        sc.world.color = (0.05, 0.05, 0.06)
        r.image_settings.file_format = "PNG"
        r.image_settings.color_depth = "8"
        r.use_stamp = True
        for attr in dir(r):
            if attr.startswith("use_stamp_") and isinstance(getattr(r, attr), bool):
                setattr(r, attr, attr == "use_stamp_note")
        r.stamp_font_size = max(11, RES // 26)


def tile_size():
    rx, ry = _saved_res
    return (RES, round(RES * ry / rx)) if rx <= ry else (round(RES * rx / ry), RES)


def render_to(path, border=None):
    r = sc.render
    rx, ry = _saved_res
    tw, th = tile_size()
    r.resolution_x, r.resolution_y = rx, ry
    if border is None:
        r.use_border = False
        r.resolution_percentage = max(1, round(100 * tw / rx))
    else:
        x0, x1, y0, y1 = border
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, y0, y1
        r.resolution_percentage = max(1, min(2000, round(100 * tw / (rx * (x1 - x0)))))
    r.filepath = path
    bpy.ops.render.render(write_still=True)


def load_px(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1, :, :3]


_decode = {}


def decode(px):
    def lin2srgb(x):
        x = np.clip(x, 0, None)
        return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)

    def ids(v):
        c = np.clip(np.rint(v * 255), 0, 255).astype(np.int64)
        return (c[..., 0] << 16) | (c[..., 1] << 8) | c[..., 2]
    if "mode" not in _decode:
        known = np.array(sorted(set(NAME_OF) | {WORLD_ID}))
        fa, fb = np.isin(ids(px), known).mean(), np.isin(ids(lin2srgb(px)), known).mean()
        _decode["mode"] = "direct" if fa >= fb else "srgb"
        print(f"glitch hunt: object colours decode {_decode['mode']} ({max(fa, fb) * 100:.1f} % of pixels known)",
              flush=True)
    return ids(px) if _decode["mode"] == "direct" else ids(lin2srgb(px))


def blobs(mask, min_px):
    """Connected blobs of a mask: (pixels, centre x, centre y) with y up, biggest first."""
    h, w = mask.shape
    done_ = np.zeros_like(mask)
    out = []
    for y0, x0 in zip(*[a.tolist() for a in np.nonzero(mask)]):
        if done_[y0, x0]:
            continue
        stack, pts = [(y0, x0)], []
        done_[y0, x0] = True
        while stack:
            y, x = stack.pop()
            pts.append((y, x))
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not done_[yy, xx]:
                    done_[yy, xx] = True
                    stack.append((yy, xx))
        if len(pts) >= min_px:
            arr = np.array(pts)
            out.append((len(pts), float(arr[:, 1].mean() / w), float(1 - arr[:, 0].mean() / h)))
    return sorted(out, reverse=True)


def see_through(f, cam, tmp, out):
    """INSIDE (the back of a surface is the first thing the camera meets) and VOID (the world below the horizon)."""
    sh = sc.display.shading
    paths = []
    for cull in (False, True):
        sh.show_backface_culling = cull
        p = os.path.join(tmp, f"id_{f}_{int(cull)}.exr")
        render_to(p)
        paths.append(p)
    a, b = decode(load_px(paths[0])), decode(load_px(paths[1]))
    h, w = a.shape
    total = h * w
    min_px = max(25, int(0.0002 * total))
    diff = (a != b) & (a != WORLD_ID)
    for oid in np.unique(a[diff]).tolist():
        name = NAME_OF.get(int(oid))
        o = bpy.data.objects.get(name) if name else None
        if o is None or QUIET.search(o.name) or is_sheet(o) or o.type in ("FONT", "CURVES") or passable(o):
            continue
        if FOLIAGE.search(o.name) or any(FOLIAGE.search(s_.material.name) for s_ in getattr(o, "material_slots", [])
                                         if s_.material):
            continue
        mine = a == oid
        back = diff & mine
        if back.sum() >= 0.9 * mine.sum():               # all of it backwards: flipped normals, not a hole
            if back.sum() >= min_px:
                out.append(dict(kind="FLIPPED", frame=f, who=OWNER.get(o.name, ""), what=o.name,
                                area_pct=round(100 * back.sum() / total, 2), seen=0, xy=None))
            continue
        for size, x, y in blobs(back, min_px)[:2]:
            out.append(dict(kind="INSIDE", frame=f, who=OWNER.get(o.name, ""), what=o.name,
                            area_pct=round(100 * size / total, 2), seen=1, xy=(x, y)))
    world = a == WORLD_ID
    if world.any():
        fr = cam.data.view_frame(scene=sc)                     # top right, bottom right, bottom left, top left
        R = cam.matrix_world.to_3x3()
        tr, br, bl, tl = (np.array(tuple(R @ v)) for v in fr)
        u = (np.arange(w) + 0.5) / w
        v = 1 - (np.arange(h) + 0.5) / h
        d = bl[None, None, :] + u[None, :, None] * (br - bl)[None, None, :] + v[:, None, None] * (tl - bl)[None, None, :]
        dz = d[..., 2] / np.linalg.norm(d, axis=2)
        below = world & (dz < -math.sin(math.radians(2)))
        if below.sum() >= 0.0005 * total:
            bl_ = blobs(below, min_px)
            out.append(dict(kind="VOID", frame=f, who="", what="the world below the horizon",
                            area_pct=round(100 * below.sum() / total, 2), seen=1,
                            xy=(bl_[0][1], bl_[0][2]) if bl_ else None))
    return a


def coverage(ids_img):
    u, c = np.unique(ids_img, return_counts=True)
    return {NAME_OF[int(k)]: n / ids_img.size for k, n in zip(u.tolist(), c.tolist()) if int(k) in NAME_OF}


# ------------------------------------------------------------------------------------------------ per shot
_peak = {}


def image_peak(img):
    """The brightest 0.005 % of an environment image: its sun."""
    if img.name not in _peak:
        try:
            px = np.empty(img.size[0] * img.size[1] * 4, np.float32)
            img.pixels.foreach_get(px)
            _peak[img.name] = float(np.percentile(px.reshape(-1, 4)[:, :3].max(1), 99.995))
        except Exception:
            _peak[img.name] = None
    return _peak[img.name]


def hdri_peak():
    """The world's sun as the render sees it on this frame: each environment image's peak times its Background
    strength and its share in the Mix Shaders (keyed factors read on the current frame), summed."""
    nt = sc.world.node_tree if sc.world else None
    out = next((n for n in nt.nodes if n.type == "OUTPUT_WORLD" and n.is_active_output), None) if nt else None
    if out is None:
        return None

    def env_of(sock, depth=0):
        if not sock.is_linked or depth > 6:
            return None
        n = sock.links[0].from_node
        if n.type == "TEX_ENVIRONMENT":
            return n.image
        for s in n.inputs:
            img = env_of(s, depth + 1)
            if img is not None:
                return img
        return None

    def walk(sock, w, depth=0):
        if not sock.is_linked or depth > 12 or w <= 0:
            return 0.0
        n = sock.links[0].from_node
        if n.type == "BACKGROUND":
            img = env_of(n.inputs["Color"])
            pk = image_peak(img) if img is not None else None
            st = n.inputs["Strength"]
            return w * (st.default_value if not st.is_linked else 1.0) * (pk or 0.0)
        if n.type == "MIX_SHADER":
            fac = n.inputs[0].default_value if not n.inputs[0].is_linked else 0.5
            return walk(n.inputs[1], w * (1 - fac), depth + 1) + walk(n.inputs[2], w * fac, depth + 1)
        if n.type == "ADD_SHADER":
            return walk(n.inputs[0], w, depth + 1) + walk(n.inputs[1], w, depth + 1)
        return 0.0
    return walk(out.inputs["Surface"], 1.0) or None


def lights_check(f, out):
    suns = [L for L in sc.objects if L.type == "LIGHT" and L.data.type == "SUN" and renders(L)
            and L.data.energy > 0.05 and getattr(L.data, "use_shadow", True)]
    suns.sort(key=lambda L: -L.data.energy)
    if len(suns) >= 2 and suns[1].data.energy >= 0.25 * suns[0].data.energy:
        out.append(dict(kind="SHADOW", frame=f, who="", what=f"{suns[0].name} and {suns[1].name}",
                        note="two sun lamps cast shadows", seen=1, xy=None))
    w = sc.world
    if suns and w and ENGINE.startswith("BLENDER_EEVEE") and getattr(w, "use_sun_shadow", False):
        peak, thr = hdri_peak(), getattr(w, "sun_threshold", 10.0)
        if peak is not None and peak > thr:
            out.append(dict(kind="SHADOW", frame=f, who="", what=f"the world's HDRI sun and {suns[0].name}",
                            note=f"the HDRI peaks at {peak:.0f}, over the sun threshold {thr:g}, so EEVEE casts a "
                                 f"second sun shadow next to the lamp's", seen=1, xy=None))


def material_checks(f, cov, out):
    for name, frac in cov.items():
        o = bpy.data.objects.get(name)
        if o is None or volume_only(o) or o.type not in ("MESH", "CURVE", "SURFACE", "FONT"):
            continue
        if frac >= 0.0005 and not any(s.material for s in o.material_slots):
            out.append(dict(kind="NOMAT", frame=f, who=OWNER.get(name, ""), what=name,
                            area_pct=round(frac * 100, 2), seen=1, xy=None))
        if frac >= 0.01 and o.type == "MESH" and name not in OWNER and len(o.data.polygons) <= 12:
            out.append(dict(kind="PLAIN", frame=f, who="", what=name, faces=len(o.data.polygons),
                            area_pct=round(frac * 100, 2), seen=1, xy=None))


def label(fl):
    k = fl["kind"]
    if k in ("GEAR", "PEOPLE", "PROP", "SET", "BURIED"):
        s = f"{fl['who']} ({fl['part']}) {fl['depth_cm']} cm inside {fl['what']}"
        return s + (f", {fl['inside_pct']} % of him inside and almost unseen" if k == "BURIED" else "")
    if k == "GAP":
        return f"{fl['what']} {fl['gap_cm']} cm from {fl['other']} ({fl['px']} px on screen)"
    if k in ("INSIDE", "VOID"):
        return f"{fl['what']}: {fl['area_pct']} % of the frame"
    if k == "FLIPPED":
        return f"{fl['what']} faces the camera with its back faces ({fl['area_pct']} % of the frame): flipped normals"
    if k == "NEARCLIP":
        return f"the lens cuts {fl['what']} ({fl['verts']} vertices in front of the near clip)"
    if k == "SHADOW":
        return f"{fl['what']}: {fl['note']}"
    if k == "PLAIN":
        return f"{fl['what']}: {fl['faces']} faces over {fl['area_pct']} % of the frame"
    if k == "NOMAT":
        return f"{fl['what']} has no material ({fl['area_pct']} % of the frame)"
    return str(fl)


def is_fault(fl):
    k = fl["kind"]
    if k == "BURIED":
        return True
    if k in TH:
        return fl["seen"] > 0 and fl["depth_cm"] >= TH[k] * 100 and fl["verts"] >= NMIN[k]
    return bool(fl.get("seen"))


def spells(flags):
    """One row per (kind, who, what): its frames, its worst moment, how many checked frames had it as a fault."""
    rows = {}
    for fl in flags:
        key = (fl["kind"], fl.get("who", ""), fl["what"], fl.get("other", ""))
        size = fl.get("depth_cm") or fl.get("gap_cm") or fl.get("area_pct") or fl.get("verts") or 0
        r = rows.get(key)
        if r is None:
            r = rows[key] = dict(fl, frames=[fl["frame"], fl["frame"]], hits=0, faults=0, worst=-1)
        r["frames"] = [min(r["frames"][0], fl["frame"]), max(r["frames"][1], fl["frame"])]
        r["hits"] += 1
        fault = is_fault(fl)
        r["faults"] += int(fault)
        if (fault, size) >= (r.get("_wf", False), r["worst"]):
            r.update({k: v for k, v in fl.items() if k != "frames"}, worst=size, _wf=fault)
    for r in rows.values():
        r.pop("_wf", None)
    return list(rows.values())


def head_box(rig, proj):
    pb = next((b for b in rig.pose.bones if b.name.lower() in ("head", "def-head", "mixamorig:head")), None) or \
        next((b for b in rig.pose.bones if "head" in b.name.lower() and "top" not in b.name.lower()), None)
    if pb is None:
        return None
    mw = rig.matrix_world
    top, base = mw @ pb.tail, mw @ pb.head
    chest = base + (base - top) * 1.2
    p = proj(np.array([tuple(top), tuple(chest)]))
    if (p[:, 2] <= 0).any():
        return None
    cx, cy = float(p[:, 0].mean()), float(p[:, 1].mean())
    size = float(max(abs(p[0, 1] - p[1, 1]), abs(p[0, 0] - p[1, 0])))
    if not (0 <= cx <= 1 and 0 <= cy <= 1) or size < 0.03:
        return None
    return cx, cy, size


def crop(cx, cy, hfrac):
    """A box of the tile's shape around (cx, cy), hfrac of the frame tall, kept inside the frame."""
    rx, ry = _saved_res
    tw, th = tile_size()
    hfrac = min(1.0, max(0.1, hfrac))
    wfrac = min(1.0, hfrac * ry / rx * tw / th)
    x0 = min(max(0.0, cx - wfrac / 2), 1 - wfrac)
    y0 = min(max(0.0, cy - hfrac / 2), 1 - hfrac)
    return x0, x0 + wfrac, y0, y0 + hfrac


def sheet(shot, rows, tmp):
    render_setup("sheet")
    r = sc.render
    tiles = []
    f0, f1 = shot["f0"], shot["f1"]
    mid = (f0 + f1) // 2

    def shoot(note, border=None):
        r.stamp_note_text = note[:150]
        p = os.path.join(tmp, f"t_{len(tiles):03d}.png")
        render_to(p, border)
        tiles.append(p)

    for f, tag in ((f0, "first"), (mid, "middle"), (f1, "last")):
        sc.frame_set(f)
        sc.camera = shot["cam"]
        shoot(f"{shot['id']} f{f} ({tag})")
    sc.frame_set(mid)
    sc.camera = shot["cam"]
    proj = projector(shot["cam"], bpy.context.evaluated_depsgraph_get())
    heads = []
    for an, A in ACTORS.items():
        if any(renders(m) for m in A["deform"]):
            hb = head_box(A["rig"], proj)
            if hb:
                heads.append((hb[2], an, hb))
    for size, an, (cx, cy, s) in sorted(heads, reverse=True)[:4]:
        shoot(f"{shot['id']} f{mid} {an}", crop(cx, cy, s * 1.5))
    shown = 0
    for row in sorted(rows, key=lambda x: (-x["faults"], -x["worst"])):
        if not row["faults"] or row.get("xy") is None or shown >= 6:
            continue
        sc.frame_set(row["frame"])
        sc.camera = shot["cam"]
        shoot(f"!! {row['kind']} f{row['frame']} {label(row)}", crop(row["xy"][0], row["xy"][1], 0.3))
        shown += 1
    os.makedirs(os.path.join(OUT, "sheets"), exist_ok=True)
    # a shot named "14 | 01 / A foundation" would make a folder of "/": the sheet write failed and stopped the whole
    # hunt (The Line, 2026-12-06)
    out = os.path.join(OUT, "sheets", f"{shot['id'].replace(os.sep, '-')}.jpg")
    tw, th = tile_size()
    for t in tiles:                    # one size for all: a size change would restart ffmpeg's tile filter
        img = bpy.data.images.load(t, check_existing=False)
        if tuple(img.size) != (tw, th):
            img.scale(tw, th)
            img.save()
        bpy.data.images.remove(img)
    cols = min(7, len(tiles))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", os.path.join(tmp, "t_%03d.png"), "-vf",
                    f"tile={cols}x{math.ceil(len(tiles) / cols)}:padding=4:color=white", "-frames:v", "1",
                    "-update", "1", "-q:v", "3", out], check=True)
    return out


# ------------------------------------------------------------------------------------------------ run
report = dict(file=bpy.data.filepath, shots=[], thresholds=dict(TH, GAP=[GAP_MIN, GAP_MAX], GAP_PX=GAP_PX))
tmp_root = tempfile.mkdtemp(prefix="glitch_hunt_")
if RENDERS:
    setup_ids()
if SHEETS:
    viewport_colours()
n_faults = 0
for shot in SHOTS:
    t0 = time.time()
    f0, f1, cam = shot["f0"], shot["f1"], shot["cam"]
    mid = (f0 + f1) // 2
    frames = sorted(set(list(range(f0, f1 + 1, STEP)) + [f0, mid, f1]))
    flags, done_gaps = [], set()
    tmp = os.path.join(tmp_root, shot["id"])
    os.makedirs(tmp, exist_ok=True)
    for f in frames:
        sc.frame_set(f)
        sc.camera = cam
        _frame_cache.clear()
        ray_skip_update()
        dg = bpy.context.evaluated_depsgraph_get()
        proj = projector(cam, dg)
        view_objs = {o.name: o for o in SOLID if renders(o) and in_view(o, proj)}
        clip_frame(f, cam, dg, proj, view_objs, flags)
        near_clip(f, cam, dg, proj, view_objs, flags)
        if f in (f0, mid, f1):
            gap_check(f, cam, dg, proj, view_objs, flags, done_gaps)
        if f == mid:
            lights_check(f, flags)
    if RENDERS:
        render_setup("id")
        for f in sorted({f0, mid, f1}):
            sc.frame_set(f)
            sc.camera = cam
            ids = see_through(f, cam, tmp, flags)
            if f == mid:
                material_checks(f, coverage(ids), flags)
    rows = spells(flags)
    rows.sort(key=lambda r: (-r["faults"], r["kind"], -r["worst"]))
    faults = [r for r in rows if r["faults"]]
    n_faults += len(faults)
    for r in faults:
        print(f"!! {shot['id']} {r['kind']:8s} f{r['frames'][0]}-{r['frames'][1]} "
              f"(worst f{r['frame']}, a fault on {r['faults']} of {r['hits']} checked frames): {label(r)}", flush=True)
    sheet_path = sheet(shot, rows, tmp) if SHEETS else None
    report["shots"].append(dict(id=shot["id"], frames=[f0, f1], checked=len(frames), flags=rows, sheet=sheet_path))
    print(f"== {shot['id']} f{f0}-{f1}: {len(faults)} fault(s) in view, {len(rows) - len(faults)} other flag(s), "
          f"{time.time() - t0:.0f} s" + (f", sheet {sheet_path}" if sheet_path else ""), flush=True)
    json.dump(report, open(os.path.join(OUT, "glitches.json"), "w"), indent=1, default=float)
bad = [s["id"] for s in report["shots"] if any(r["faults"] for r in s["flags"])]
print(f"glitch hunt: {len(SHOTS)} shot(s), {n_faults} fault(s) in view in {len(bad)} shot(s): "
      f"{', '.join(bad) or 'none'}; {time.time() - T_START:.0f} s." +
      (f" Look at every sheet in {os.path.join(OUT, 'sheets')}." if SHEETS else ""), flush=True)
