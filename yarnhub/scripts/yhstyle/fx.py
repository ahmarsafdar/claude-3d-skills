"""The gun beat, keyed from plan/events.json (yarnhub skill; runs inside Blender).

A shot fired is the style's unit of action, and it is always the same chain: the gun recoils, the hull rocks on its
suspension, a flash lights the hull for two frames, the round travels, the armour sparks, the target jolts. build()
keys that chain for every event of the plan, on the frame the narration puts it:

    {"kind": "fire",  "gun": "pershing", "target": "panther.side_l", "shell": "A08"}
        gun      the subject that fires: PT_<gun>.muzzle, <gun>_barrel (recoils), <gun>_body (rocks)
        target   a subject, one of its points, or a world point [x, y, z]; "shell" names the shot that rides behind
                 the round (the whole flight fitted to that shot, or its last seconds: the shot's own "last");
                 "calibre" mm (88) scales the flash, the recoil and the rock; "v" m/s (850);
                 "off": [x, y, z] world metres from the point, so three rounds make three holes;
                 "miss": [x, y, z] metres off the target (then nothing is hit: earth is thrown up, or over a sea a
                 column of water); "hit": false for no hit at all; "round": false for the gun firing with no round
                 drawn (a salvo whose twenty-second flight the film does not follow)
        also     "muzzle" and "barrel" for a further gun ("hood.muzzle2", "hood_barrel2"), "body" for what rocks;
                 "brake": true or false, the side jets of a muzzle brake (default: guns under 130 mm have one);
                 "recoil" metres, "rock" (a multiple of the hull's kick), "light" watts of the flash;
                 "smoke": the muzzle smoke and dust against the default amount (1.0; 0.4 for a gunsight that has
                 to see its own round land, 0 for none)
    {"kind": "hit",   "target": "panther.side_l", "from": "pershing", "macro": "A09"}
        a round landing: flash, sparks, the target's jolt. "macro" names the slow-motion close-up of it (sparks
        slowed 8 times there); "result": "bounce" throws the sparks along the plate. A fire event makes its own hit
        when the round arrives, unless the plan has a hit on that target within 6 s after it (then the round is
        timed to that one). A strike that lands in real time while another strike's "macro" shot is still on the
        same target is kept out of the picture there (its marker stays, its smoke starts on the cut): slowed time
        and real time never share a frame.
    {"kind": "burst", "gun": "harrier", "target": "mirage", "dur": 0.8}      tracers, "rate" a second (10)
    {"kind": "blast", "at": "ship.top" or [x, y, z], "size": 6}              a fireball "size" metres across, there
                 for four frames; its stand-in smoke swells to three and a half times that and is gone after "smoke"
                 seconds (6). A magazine going up is a chain of blasts, each higher and larger, a few frames apart
    {"kind": "burn",  "at": "panther.top", "dur": 30, "size": 2.4}           it burns: a smoke column from here on,
                 each puff "size" metres (2.4: a tank; a ship's fire is 8-15)
    {"kind": "splash", "at": "hood.side_l" or [x, y, 0], "off": [40, -60, 0], "calibre": 380}
                 a shell falling in the sea: a column of water (14 m high for an 88, 60 m for a 380: ESTIMATE)

Every event has "t" (seconds, from the planner). What is built: FX_* objects in the "FX" collection (flash, lights,
round, sparks), stand-in smoke in "FX_standin" (grey puffs so the blocking reads: replace them with real smoke,
references/blender-route.md), and empties in "FX_markers" where the smoke, dust and fire of the finished film
attach. Nothing switches visibility mid-shot: parts wait at zero size and appear with a CONSTANT key, so the
cinematic skill's pop-in and key checks stay clean. The recoil and the rock are keyed on delta transforms, so they
add to whatever animation the model already has. Sizes and strengths are ESTIMATES to be judged in the viewport.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import bl

Z = Vector((0.0, 0.0, 1.0))
G = 9.81
SLOW = 8.0                 # ESTIMATE: how much an impact macro slows time
SHELL_V = 850.0            # m/s, a 1944 anti-tank round; the event's "v" overrides
ROCK_DEG = 1.1             # ESTIMATE: a 40-tonne tank's hull kick firing an 88 mm gun
JOLT_DEG = 0.45            # ESTIMATE: the same hull struck by one
REF_TONNES = 40.0          # the weight those two estimates were made for


def weight(name, k):
    """How hard a round of calibre k (against 88 mm) moves the subject that fires or takes it. Without a mass on
    SUBJ_<name> it is k, the tank-sized case these numbers were composed for. With one (tonnes), the round's
    momentum goes as the cube of its calibre and the kick as momentum over mass, never more than k: a battleship
    firing 380 mm guns does not rock, a jeep struck by a 75 mm round does."""
    root = bpy.data.objects.get("SUBJ_" + str(name))
    m = root.get("mass") if root is not None else None
    return k if not m else min(k, k ** 3 * REF_TONNES / float(m))
DELTA = ("delta_location", "delta_rotation_euler")
PUFF0 = 0.25 / 1.6          # a stand-in puff starts at this share of its final size


# ------------------------------------------------------------------------------------------------- materials
def _glow(name, hot, edge, strength, soft=True):
    """An emission that is white-hot face on and falls to its colour and to nothing at the edges, so a flash on a
    plain mesh reads as light rather than as a painted ball."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    if not soft:
        em.inputs["Color"].default_value = (*hot, 1.0)
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        return m
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*hot, 1.0)
    mix.inputs[7].default_value = (*edge, 1.0)
    nt.links.new(lw.outputs["Facing"], mix.inputs["Factor"])
    nt.links.new(mix.outputs[2], em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 1.6
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    ms = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(pw.outputs[0], ms.inputs["Fac"])
    nt.links.new(em.outputs[0], ms.inputs[1])
    nt.links.new(tr.outputs[0], ms.inputs[2])
    nt.links.new(ms.outputs[0], out.inputs["Surface"])
    for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED")):
        try:
            setattr(m, attr, val)
        except (AttributeError, TypeError):
            pass
    return m


def _smoke_mat(rgb, peak):
    """Stand-in smoke that thins as it swells: the opacity is read from the puff's own size, so nothing but its
    transform is keyed (a keyed opacity fading through a cut is exactly what the cinematic skill's key check is
    there to catch, and fifty honest smoke fades would bury a real one)."""
    name = "YH_smoke_" + "".join(f"{int(c * 255):02x}" for c in rgb) + f"_{int(peak * 100):02d}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = 1.0
    vt = nt.nodes.new("ShaderNodeVectorTransform")          # the puff's scale: a unit vector carried to world space
    vt.vector_type, vt.convert_from, vt.convert_to = "VECTOR", "OBJECT", "WORLD"
    vt.inputs[0].default_value = (1.0, 0.0, 0.0)
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(vt.outputs[0], ln.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")                 # scale 0.156 (new) -> 1 (spent)
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = PUFF0, 1.0
    nt.links.new(ln.outputs["Value"], mr.inputs["Value"])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.2
    nt.links.new(mr.outputs[0], pw.inputs[0])
    al = nt.nodes.new("ShaderNodeMapRange")
    al.inputs["To Min"].default_value, al.inputs["To Max"].default_value = peak, 0.0
    nt.links.new(pw.outputs[0], al.inputs["Value"])
    nt.links.new(al.outputs[0], b.inputs["Alpha"])
    for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED")):
        try:
            setattr(m, attr, val)
        except (AttributeError, TypeError):
            pass
    return m


# ------------------------------------------------------------------------------------------------- meshes
def _flash_mesh(name, length, ball, brake):
    """A muzzle flash along local -Y: a ball at the muzzle, a tongue forward, and with a muzzle brake two jets
    sideways."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rx = Matrix.Rotation(math.pi / 2, 4, "X")
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=ball,
                              matrix=Matrix.Translation((0, -ball * 0.7, 0)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=ball * 0.75, radius2=ball * 0.12, depth=length,
                          matrix=Matrix.Translation((0, -length / 2 - ball * 0.4, 0)) @ rx)
    if brake:
        for sx in (1.0, -1.0):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=ball * 0.5, radius2=ball * 0.1,
                                  depth=length * 0.55,
                                  matrix=Matrix.Translation((sx * length * 0.275, -ball * 0.5, 0))
                                  @ Matrix.Rotation(-sx * math.pi / 2, 4, "Z") @ rx)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def _ball_mesh(name, r, seg=16):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def _shell_mesh(name, calibre):
    """A stand-in round along local -Y: body and ogive. The finished film swaps in the real projectile."""
    r = calibre / 2000.0
    L = r * 8.0
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rx = Matrix.Rotation(math.pi / 2, 4, "X")
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=r, radius2=r, depth=L * 0.62,
                          matrix=Matrix.Translation((0, L * 0.19, 0)) @ rx)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=r, radius2=r * 0.08, depth=L * 0.38,
                          matrix=Matrix.Translation((0, -L * 0.31, 0)) @ rx)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def _obj(name, me, mat, collection, shadow=False):
    o = bpy.data.objects.new(name, me)
    bl.link(o, collection)
    if mat is not None:
        me.materials.append(mat) if not me.materials else None
    o.visible_shadow = shadow
    o.scale = (0.0, 0.0, 0.0)
    return o


def _scale_keys(o, keys):
    """[(frame, scale)] : the first key and any key after a zero are CONSTANT (appear and vanish on the frame),
    the rest LINEAR."""
    for f, s in keys:
        o.scale = (s, s, s) if not isinstance(s, (tuple, list)) else s
        o.keyframe_insert("scale", frame=f)
    for fc in bl.fcurves(o):
        if fc.data_path != "scale":
            continue
        pts = sorted(fc.keyframe_points, key=lambda k: k.co.x)
        for a, b in zip(pts, pts[1:] + [None]):
            a.interpolation = "CONSTANT" if (abs(a.co.y) < 1e-9 or b is None or abs(b.co.y) < 1e-9) else "LINEAR"


# ------------------------------------------------------------------------------------------------- delta motion
class _Deltas:
    """Recoil, rock and jolt summed per object and frame, then keyed once on the delta transforms."""

    def __init__(self):
        self.loc, self.rot = {}, {}

    def add_loc(self, o, f, v):
        d = self.loc.setdefault(o.name, {})
        d[f] = d.get(f, Vector((0.0, 0.0, 0.0))) + v

    def add_rot(self, o, f, v):
        d = self.rot.setdefault(o.name, {})
        d[f] = d.get(f, Vector((0.0, 0.0, 0.0))) + v

    def write(self):
        for table, path in ((self.loc, "delta_location"), (self.rot, "delta_rotation_euler")):
            for name, frames in table.items():
                o = bpy.data.objects[name]
                o["yh_fx"] = True
                fs = sorted(frames)
                for i, f in enumerate(fs):
                    if i == 0 or fs[i - 1] < f - 1:                 # rest on the frame before each burst
                        setattr(o, path, (0.0, 0.0, 0.0))
                        o.keyframe_insert(path, frame=f - 1)
                    setattr(o, path, tuple(frames[f]))
                    o.keyframe_insert(path, frame=f)
                    if i + 1 == len(fs) or fs[i + 1] > f + 1:
                        setattr(o, path, (0.0, 0.0, 0.0))
                        o.keyframe_insert(path, frame=f + 1)
                setattr(o, path, (0.0, 0.0, 0.0))
                bl.interp(o, "LINEAR", path)


def _rock(t, tau=0.32, period=1.0):
    """A damped kick, 1 at its peak (0.18 s), settled by about 1.6 s."""
    return 1.94 * math.exp(-t / tau) * math.sin(2 * math.pi * t / period)


def _local_dir(o, d):
    """A level world direction in the frame an object's delta rotation turns in (its parent's)."""
    R = o.parent.matrix_world.to_3x3().normalized() if o.parent else Matrix.Identity(3)
    v = R.inverted() @ d
    v.z = 0.0
    return v.normalized() if v.length > 1e-5 else Vector((0.0, -1.0, 0.0))


def _kick(deltas, body, f0, lift_dir_world, deg, fps, dur=1.6, shove=0.0):
    """Rock `body` so its side toward lift_dir rises first."""
    d = _local_dir(body, lift_dir_world)
    axis = d.cross(Z)                                   # turning about it by +angle lifts the side at +d
    n = int(dur * fps)
    for j in range(n + 1):
        a = math.radians(deg) * _rock(j / fps) * (1.0 if j < n else 0.0)
        deltas.add_rot(body, f0 + j, Vector((axis.x * a, axis.y * a, 0.0)))
        if shove:
            deltas.add_loc(body, f0 + j, -d * shove * max(0.0, _rock(j / fps, 0.22, 1.4)) * (1.0 if j < n else 0.0))


# ------------------------------------------------------------------------------------------------- the pieces
def _point(key, t, ctx):
    return ctx.where(key if (isinstance(key, (list, tuple)) or "." in key or key not in ctx.subj) else key + ".mid", t)


def _normal(key, t, ctx, fallback):
    if isinstance(key, str) and key in ctx.pts:
        bl.set_time(t)
        return bl.facing(ctx.pts[key])[1]
    return fallback


def _flash(tag, where, parent, f, scale, fps, C, light_w, brake=True, hold=1):
    """A flash that is there on frame f and gone three frames later, with its light."""
    me = _flash_mesh("FX_flash_" + tag, 3.0 * scale, 0.75 * scale, brake) if parent is not None else \
        _ball_mesh("FX_flash_" + tag, 0.55 * scale)
    o = _obj("FX_flash_" + tag, me, _glow("YH_flash", (1.0, 0.93, 0.74), (1.0, 0.36, 0.07), 70.0), C)
    if parent is not None:
        o.parent = parent
    else:
        o.location = where
    _scale_keys(o, [(f - 1, 0.0), (f, 1.0), (f + hold, 1.25), (f + hold + 1, 0.55), (f + hold + 2, 0.0)])
    ld = bpy.data.lights.new("FX_light_" + tag, "POINT")
    ld.color = (1.0, 0.70, 0.40)
    ld.shadow_soft_size = 0.6 * scale
    lo = bpy.data.objects.new("FX_light_" + tag, ld)
    bl.link(lo, C)
    if parent is not None:
        lo.parent = parent
        lo.location = (0.0, -1.2 * scale, 0.25)
    else:
        lo.location = where + Z * 0.3
    for ff, w, mode in ((f - 1, 0.0, "CONSTANT"), (f, light_w, "LINEAR"), (f + hold, light_w * 0.45, "LINEAR"),
                        (f + hold + 2, 0.0, "CONSTANT")):
        bl.key(ld, "energy", ff, w, mode=mode)
    return o


def _puff(tag, where, f, size, fps, C, rgb=(0.42, 0.40, 0.38), life=4.5, wind=(0.5, 0.2, 0.55), flat=1.0, peak=0.5):
    """Stand-in smoke: a grey ball that swells, drifts and thins. It marks where and when the real smoke goes."""
    full = size * 1.6                                        # its size when spent; the object's scale runs PUFF0 -> 1
    o = _obj("FXS_puff_" + tag, _ball_mesh("FXS_puff_" + tag, full, 20), _smoke_mat(rgb, peak), C)
    o.location = where
    n = int(life * fps)
    o.keyframe_insert("location", frame=f)
    o.location = where + Vector(wind) * life
    o.keyframe_insert("location", frame=f + n)
    bl.interp(o, "LINEAR", "location")
    ks = [(f - 1, 0.0), (f, (PUFF0, PUFF0, PUFF0 * flat))]
    for k in (0.08, 0.2, 0.45, 1.0):
        s = (0.25 + 0.75 * (1 - math.exp(-5 * k))) * (1 + 0.6 * k) / 1.6
        ks.append((f + max(1, int(n * k)), (s, s, s * flat)))
    ks.append((f + n + 1, 0.0))
    _scale_keys(o, ks)
    return o


def _marker(tag, where, f, kind, C, **props):
    m = bl.empty("FXM_" + tag, C, size=0.5, kind="SPHERE")
    m.location = where
    m["kind"], m["frame"] = kind, int(f)
    for k, v in props.items():
        m[k] = v
    return m


def _splash(tag, where, f, k, fps, CS, CM):
    """Where a shell falls in the sea: a marker for the finished film's column of water, and a pale stand-in that
    rises out of the surface. k is the calibre against 88 mm. ESTIMATE: 14 m of water for an 88, 60 m for a 380."""
    at = Vector((where.x, where.y, 0.0))
    _marker(f"{tag}_splash", at, f, "splash", CM, calibre=88.0 * k, height=round(14.0 * k, 1))
    if CS is not None:
        # a ball centred on the surface: the sea hides its lower half, and the upper half grows into the column
        _puff(tag + "_splash", at, f, 3.5 * k / 1.6, fps, CS, rgb=(0.80, 0.84, 0.86), life=3.5,
              wind=(0.3, 0.1, 0.0), flat=4.0, peak=0.85)


def _sparks(tag, where, normal, d_in, f, fps, C, rng, n=34, slow=1.0, size=1.0, bounce=False):
    """Sparks thrown off the plate: ballistic, each alive for a fraction of a second (longer when time is slowed)."""
    me = _ball_mesh("FX_spark_" + tag, 0.02 * size, 6)
    mat = _glow("YH_spark", (1.0, 0.78, 0.38), (1.0, 0.5, 0.1), 60.0, soft=False)
    me.materials.append(mat)
    refl = d_in - 2.0 * d_in.dot(normal) * normal
    base = (refl * (0.75 if bounce else 0.35) + normal * (0.25 if bounce else 0.65)).normalized()
    side = base.cross(Z)
    side = side.normalized() if side.length > 1e-4 else Vector((1.0, 0.0, 0.0))
    up = side.cross(base)
    out = []
    for i in range(n):
        ang, spread = rng.uniform(0, 2 * math.pi), math.radians(rng.uniform(4, 62))
        v = (base * math.cos(spread) + (side * math.cos(ang) + up * math.sin(ang)) * math.sin(spread))
        v *= rng.uniform(7.0, 24.0)
        life = rng.uniform(0.22, 0.7)
        o = bpy.data.objects.new(f"FX_spark_{tag}_{i:02d}", me)
        bl.link(o, C)
        o.visible_shadow = False
        o.scale = (0.0, 0.0, 0.0)
        steps = max(2, int(life * slow * fps))
        s0 = rng.uniform(0.7, 1.6)
        for j in range(steps + 1):
            tt = j / fps / slow
            p = where + v * tt * math.exp(-0.9 * tt) - Z * 0.5 * G * tt * tt
            if p.z < 0.02:
                p.z = 0.02
            o.location = p
            o.keyframe_insert("location", frame=f + j)
        bl.interp(o, "LINEAR", "location")
        _scale_keys(o, [(f - 1, 0.0), (f, s0), (f + steps, s0 * 0.35), (f + steps + 1, 0.0)])
        out.append(o)
    return out


def _lift_dir(turret_or_point_dir):
    d = turret_or_point_dir - Z * turret_or_point_dir.dot(Z)
    return d.normalized() if d.length > 1e-4 else Vector((0.0, -1.0, 0.0))


# ------------------------------------------------------------------------------------------------- build
def clear():
    """Remove what an earlier build() made, so the build can run again on the same file."""
    for cname in ("FX", "FX_standin", "FX_markers"):
        c = bpy.data.collections.get(cname)
        if not c:
            continue
        for o in list(c.objects):
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data is not None and data.users == 0:
                (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.lights).remove(data)
    for m in [m for m in bpy.data.materials if m.name.startswith(("YH_puff_", "YH_smoke_")) and m.users == 0]:
        bpy.data.materials.remove(m)
    for o in bpy.data.objects:
        if o.get("yh_fx"):
            bl.remove_fcurves(o, DELTA)
            o.delta_location, o.delta_rotation_euler = (0, 0, 0), (0, 0, 0)
            del o["yh_fx"]


def build(events, shots, ctx, seed=7, standins=True):
    """Key every event. Returns (the full event list with the hits a shot fired makes, {key: object} of the things
    cameras follow). ctx is a shots.Ctx; its .extra and .events are filled in."""
    clear()
    fps = bl.fps()
    C, CS, CM = bl.coll("FX"), bl.coll("FX_standin"), bl.coll("FX_markers")
    rng = random.Random(seed)
    by_shot = {s["name"]: s for s in shots}
    deltas = _Deltas()
    events = sorted((dict(e) for e in events), key=lambda e: e["t"])
    for k, e in enumerate(events):
        e.setdefault("id", f"E{k + 1:02d}")
    claimed = set()
    extra, made = {}, []
    long_rounds = {}                                     # (gun, first shot, last shot) -> the rounds long in the air

    def base(key):
        return key.partition(".")[0] if isinstance(key, str) else ""       # a world point belongs to no subject

    # A slow-motion close-up holds the picture on one strike while the narration moves on. Whatever lands on the
    # same target in real time during it would break the slowed time, so it is kept out of the picture there.
    spans = []
    for e in events:
        m = by_shot.get(e.get("macro")) if e.get("macro") else None
        if m is not None and e.get("kind") in ("hit", "fire"):
            spans.append((m["f0"], m["f1"], e["id"], base(e.get("target", "")), m["name"]))

    def held_by(f, target, mine):
        """(f0, f1, shot name) of another strike's slow-motion close-up of this target that frame f falls in."""
        for f0, f1, eid, tb, name in spans:
            if eid not in mine and tb == base(target) and f0 <= f <= f1:
                return f0, f1, name
        return None

    for e in [e for e in events if e.get("kind") == "fire"]:
        gun, tag = e["gun"], e["id"]
        mkey = e.get("muzzle", gun + ".muzzle")
        if mkey not in ctx.pts:
            raise ValueError(f"fire event at {e['t']:.2f} s: no point PT_{mkey} in the scene")
        cal = float(e.get("calibre", 88.0))
        k = cal / 88.0
        f = bl.frame(e["t"])
        bl.set_time(e["t"])
        mpt = ctx.pts[mkey]
        m0, d_fire = bl.facing(mpt)
        tkey = e["target"]
        p_t = _point(tkey, e["t"], ctx)
        if e.get("off"):
            p_t = p_t + Vector(e["off"])                     # this round lands that far (world metres) from the point
        if e.get("miss"):
            p_t = p_t + Vector(e["miss"])
        # ---- when the round arrives: an explicit hit in the plan, the end of its shell shot, or its own speed
        own = None
        if e.get("hit", True) and not e.get("miss"):
            # a planned strike on this target is this round's when it falls inside the round's flight: 6 s for
            # anything near, and half as long again as the real flight for a ship's guns at 20 km
            reach = max(6.0, 1.5 * (p_t - m0).length / float(e.get("v", SHELL_V)))
            cands = [h for h in events if h.get("kind") == "hit" and h["id"] not in claimed
                     and base(h.get("target", "")) == base(tkey) and 0 < h["t"] - e["t"] <= reach]
            if cands:
                own = cands[0]
                claimed.add(own["id"])
                own.setdefault("from", gun)
                own.setdefault("calibre", cal)
                own["of"] = tag
                if e.get("off"):
                    own.setdefault("off", e["off"])
                if e.get("macro"):
                    own.setdefault("macro", e["macro"])
        shell_shot = by_shot.get(e.get("shell")) if e.get("shell") else None
        dist = (p_t - m0).length
        if own is not None:
            t_arr = own["t"]
        elif shell_shot is not None:
            t_arr = shell_shot["t1"]
        else:
            t_arr = e["t"] + dist / float(e.get("v", SHELL_V))
        # the gun leads its target: the round goes to where the point will be when it gets there, not where it was
        # when the gun fired (a ship at 28 knots is ninety metres on after six seconds)
        for _ in range(2):
            p_t = _point(tkey, t_arr, ctx) + Vector(e.get("off") or (0.0, 0.0, 0.0)) + Vector(e.get("miss") or (0.0, 0.0, 0.0))
            if own is not None or shell_shot is not None:
                break
            t_arr = e["t"] + (p_t - m0).length / float(e.get("v", SHELL_V))
        bl.set_time(e["t"])
        dist = (p_t - m0).length
        e["arrives"] = round(t_arr, 3)
        if own is None and e.get("hit", True) and not e.get("miss"):
            h = dict(kind="hit", t=round(t_arr, 3), f=bl.frame(t_arr), target=tkey, id=tag + "h", calibre=cal,
                     of=tag, **{"from": gun})
            if e.get("macro"):
                h["macro"] = e["macro"]
            if e.get("off"):
                h["off"] = e["off"]
            made.append(h)
        # ---- recoil, rock, flash, smoke
        barrel = bpy.data.objects.get(e.get("barrel", gun + "_barrel"))
        body = bpy.data.objects.get(e.get("body", gun + "_body"))
        if barrel is not None:
            R = float(e.get("recoil", 0.30 * k))
            back = Vector((0.0, 1.0, 0.0)) * R               # the barrel lies along its local -Y
            n = int(0.9 * fps)
            for j in range(n + 1):
                tt = j / fps
                a = 0.4 if j == 0 else 1.0 if tt <= 0.09 else max(0.0, 1.0 - ((tt - 0.09) / 0.75)) ** 2
                deltas.add_loc(barrel, f + j, back * a * (1.0 if j < n else 0.0))
        else:
            print(f"fx: no object {gun}_barrel, so no recoil at {e['t']:.2f} s (name the barrel so, or give the "
                  "event \"barrel\")")
        if body is not None:
            kw = weight(gun, k)
            _kick(deltas, body, f, _lift_dir(d_fire), ROCK_DEG * kw * float(e.get("rock", 1.0)), fps, shove=0.035 * kw)
        else:
            print(f"fx: no object {gun}_body, so no hull rock at {e['t']:.2f} s")
        # a muzzle brake throws the flash sideways: most tank and anti-tank guns of the 1940s have one, a ship's
        # guns and a howitzer do not
        _flash(tag, None, mpt, f, k, fps, C, light_w=float(e.get("light", 60000.0 * k * k)),
               brake=e.get("brake", cal < 130.0))
        ground = Vector((m0.x, m0.y, 0.0))
        sm = max(0.0, float(e.get("smoke", 1.0)))            # the muzzle smoke against the default amount
        _marker(f"{tag}_muzzle_smoke", m0, f, "muzzle_smoke", CM, calibre=cal, amount=sm)
        _marker(f"{tag}_dust", ground, f, "dust_ring", CM, calibre=cal, amount=sm)
        if standins and sm > 0.0:
            _puff(tag + "_muzzle", m0 + d_fire * 1.2 * k, f, 2.6 * k * sm, fps, CS, life=4.5)
            if m0.z < 4.0:
                _puff(tag + "_dust", ground + d_fire * 1.5 * k, f + 1, 3.4 * k * sm, fps, CS, rgb=(0.46, 0.41, 0.33),
                      life=3.5, wind=(0.4, 0.15, 0.2), flat=0.35, peak=0.38)
        # ---- the round
        if shell_shot is not None:
            ta, fa = shell_shot["t0"], shell_shot["f0"]
            a0 = 0.05
            if shell_shot.get("last"):                       # the shot shows only the end of the flight
                a0 = min(0.95, max(0.05, 1.0 - float(shell_shot["last"]) * float(e.get("v", SHELL_V)) / max(dist, 1e-3)))
        else:
            ta, fa, a0 = e["t"], f, 0.0
        fb = max(fa + 1, bl.frame(t_arr))
        if shell_shot is not None:
            # The ride ends on a cut, and the strike belongs to the shot that follows it, inside its first second
            # (not on its first frame: a flash on a cut reads as a fault). Anything else leaves the round in the
            # air through shots that are about something else, or the camera riding on with nothing to follow.
            late = (fb - shell_shot["f1"] - 1) / fps
            if late > 1.0:
                print(f"fx: the round that {shell_shot['name']} rides lands {late:.2f} s after that shot ends: on the "
                      f"cut it is still {(1.0 - a0) * dist * (fb - shell_shot['f1'] - 1) / max(fb - fa, 1):.0f} m short, "
                      "and it flies on through what follows. Key its hit inside the first second of the shot after "
                      "the ride (\"shot\": \"<that shot>\", \"offset\": 0.3).")
            elif late < -1.5 / fps:
                print(f"fx: the round that {shell_shot['name']} rides lands {-late:.2f} s before that shot ends, and the "
                      "camera rides on with nothing to follow. Key its hit inside the first second of the shot after "
                      "the ride, or cut the ride there.")
        draw = bool(e.get("round", True)) or shell_shot is not None
        if draw and shell_shot is None and (fb - fa) / fps > 4.0:
            seen = [s_["name"] for s_ in shots if s_["f0"] <= fb and s_["f1"] >= fa]
            if len(seen) > 1:
                long_rounds.setdefault((gun, seen[0], seen[-1]), []).append((tag, e["t"], (fb - fa) / fps))
        if draw:
            sh = _obj("FX_shell_" + tag, _shell_mesh("FX_shell_" + tag, cal),
                      bl.material("YH_round", (0.13, 0.12, 0.11), rough=0.35, metal=0.9), C)
            tr_me = bpy.data.meshes.new("FX_tracer_" + tag)                     # the tracer element in its base
            bm = bmesh.new()
            bmesh.ops.create_circle(bm, cap_ends=True, segments=16, radius=cal / 2000.0 * 0.55,
                                    matrix=Matrix.Translation((0, cal / 2000.0 * 8.0 * 0.501, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
            bm.to_mesh(tr_me)
            bm.free()
            tr_me.materials.append(_glow("YH_tracer", (1.0, 0.72, 0.42), (1.0, 0.3, 0.1), 18.0, soft=False))
            tr_o = bpy.data.objects.new("FX_tracer_" + tag, tr_me)
            bl.link(tr_o, C)
            tr_o.parent = sh
            tr_o.visible_shadow = False
            d = (p_t - m0).normalized()
            sh.rotation_mode = "QUATERNION"
            sh.rotation_quaternion = d.to_track_quat("-Y", "Z")
            sh.location = m0 + (p_t - m0) * a0
            sh.keyframe_insert("location", frame=fa)
            sh.location = p_t
            sh.keyframe_insert("location", frame=fb)
            bl.interp(sh, "LINEAR", "location")
            mine = {tag, tag + "h"} | ({own["id"]} if own is not None else set())
            held = held_by(fb, tkey, mine) if shell_shot is None else None
            if held is None:
                _scale_keys(sh, [(fa - 1, 0.0), (fa, 1.0), (fb, 0.0)])
            elif fa < held[0]:                                   # in flight before the close-up starts: gone on its cut
                _scale_keys(sh, [(fa - 1, 0.0), (fa, 1.0), (held[0], 0.0)])
            else:                                                # its whole flight is inside the close-up: not built
                for o in (tr_o, sh):
                    data = o.data
                    bpy.data.objects.remove(o, do_unlink=True)
                    if data.users == 0:
                        bpy.data.meshes.remove(data)
                sh = None
            if e.get("shell") and sh is not None:
                sh["aim"] = [p_t.x, p_t.y, p_t.z]               # where it is going: the shot that rides it looks there
                extra["fx.shell." + e["shell"]] = sh
        if e.get("miss"):
            if bpy.data.objects.get("Sea") is not None and p_t.z < 2.0:
                _splash(tag + "_miss", p_t, fb, k, fps, CS if standins else None, CM)
            else:
                _marker(f"{tag}_miss", p_t, fb, "ground_hit", CM)
                if standins:
                    _puff(tag + "_miss", Vector((p_t.x, p_t.y, max(p_t.z, 0.3))), fb, 2.2 * k, fps, CS,
                          rgb=(0.40, 0.35, 0.28), life=3.0)

    events = sorted(events + made, key=lambda e: e["t"])
    for e in [e for e in events if e.get("kind") == "hit"]:
        tag, tkey = e["id"], e["target"]
        cal = float(e.get("calibre", 88.0))
        k = cal / 88.0
        macro = by_shot.get(e.get("macro")) if e.get("macro") else None
        slow = float(e.get("slow", SLOW)) if macro is not None else 1.0
        f = bl.frame(e["t"])
        p = _point(tkey, e["t"], ctx)
        if e.get("off"):
            p = p + Vector(e["off"])
        src = e.get("from")
        if src:
            skey = src + ".muzzle" if (src + ".muzzle") in ctx.pts else src
            d_in = (p - _point(skey, e["t"], ctx))
            d_in = d_in.normalized() if d_in.length > 1e-3 else Vector((0.0, 1.0, 0.0))
        else:
            d_in = -_normal(tkey, e["t"], ctx, Vector((0.0, -1.0, 0.0)))
        nrm = _normal(tkey, e["t"], ctx, -d_in)
        held = held_by(f, tkey, {tag, e.get("of")}) if macro is None else None
        if held is not None:
            e["held"] = held[2]
            print(f"fx: the strike at {e['t']:.2f} s ({tag}) lands while {held[2]} is still on its slow-motion "
                  f"close-up of {base(tkey)}: its flash, sparks and jolt are left out of the picture there, and its "
                  "smoke starts on the cut")
            _marker(f"{tag}_hit", p, f, "hit_" + str(e.get("result", "penetrate")), CM, target=str(tkey),
                    held=held[2])
            if standins and e.get("result") != "bounce":
                _puff(tag + "_hit", p + nrm * 0.4, held[1] + 1, 1.8 * k, fps, CS, rgb=(0.22, 0.21, 0.20), life=5.0,
                      wind=(0.3, 0.1, 0.9), peak=0.55)
            continue
        hold = 3 if macro is not None else 1
        _flash(tag, p + nrm * 0.05, None, f, (0.3 if macro is not None else 0.8) * k, fps, C,
               light_w=float(e.get("light", (600.0 if macro is not None else 9000.0) * k * k)), hold=hold)
        # seen from across a square a spark has to be a few centimetres to register; in the macro it is a grain
        _sparks(tag, p + nrm * 0.03, nrm, d_in, f, fps, C, rng, n=int(e.get("sparks", 34)), slow=slow,
                size=k * (0.22 if macro is not None else 1.0), bounce=e.get("result") == "bounce")
        body = bpy.data.objects.get(base(tkey) + "_body")
        if body is not None:
            _kick(deltas, body, f, _lift_dir(-d_in), JOLT_DEG * weight(base(tkey), k) * float(e.get("jolt", 1.0)), fps,
                  dur=1.3 * min(slow, 2.0))
        _marker(f"{tag}_hit", p, f, "hit_" + str(e.get("result", "penetrate")), CM, target=str(tkey))
        if standins and e.get("result") != "bounce":
            # in a slow-motion macro the smoke has barely begun: it starts on the cut out of that shot
            fp = macro["f1"] + 1 if macro is not None else f + 1
            _puff(tag + "_hit", p + nrm * 0.4, fp, 1.8 * k, fps, CS, rgb=(0.22, 0.21, 0.20), life=5.0,
                  wind=(0.3, 0.1, 0.9), peak=0.55)

    for e in [e for e in events if e.get("kind") == "burst"]:
        tag, gun = e["id"], e["gun"]
        mkey = e.get("muzzle", gun + ".muzzle")
        if mkey not in ctx.pts:
            raise ValueError(f"burst at {e['t']:.2f} s: no point PT_{mkey} in the scene")
        rate, dur, v = float(e.get("rate", 10.0)), float(e.get("dur", 0.8)), float(e.get("v", 900.0))
        cal = float(e.get("calibre", 30.0))
        me = _shell_mesh("FX_tracer_" + tag, max(cal * 3.0, 60.0))
        mat = _glow("YH_tracer", (1.0, 0.72, 0.42), (1.0, 0.3, 0.1), 18.0, soft=False)
        me.materials.append(mat)
        for i in range(max(1, int(rate * dur))):
            ti = e["t"] + i / rate
            fi = bl.frame(ti)
            bl.set_time(ti)
            m0, d0 = bl.facing(ctx.pts[mkey])
            p_t = _point(e["target"], ti, ctx) if e.get("target") else m0 + d0 * 1200.0
            p_t = p_t + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * float(e.get("spread", 1.5))
            o = bpy.data.objects.new(f"FX_tracer_{tag}_{i:02d}", me)
            bl.link(o, C)
            o.visible_shadow = False
            o.scale = (0.0, 0.0, 0.0)
            o.rotation_mode = "QUATERNION"
            o.rotation_quaternion = (p_t - m0).normalized().to_track_quat("-Y", "Z")
            fb = max(fi + 1, bl.frame(ti + (p_t - m0).length / v))
            o.location = m0
            o.keyframe_insert("location", frame=fi)
            o.location = p_t
            o.keyframe_insert("location", frame=fb)
            bl.interp(o, "LINEAR", "location")
            _scale_keys(o, [(fi - 1, 0.0), (fi, 1.0), (fb, 0.0)])
        _marker(f"{tag}_burst", _point(mkey, e["t"], ctx), bl.frame(e["t"]), "burst", CM, dur=dur)

    for e in [e for e in events if e.get("kind") == "blast"]:
        tag = e["id"]
        size = float(e.get("size", 6.0))
        f = bl.frame(e["t"])
        p = _point(e["at"], e["t"], ctx)
        _flash(tag, p, None, f, size / 0.9, fps, C, light_w=float(e.get("light", 40000.0 * size * size)), hold=2)
        _sparks(tag, p, Z.copy(), -Z, f, fps, C, rng, n=int(e.get("sparks", 48)), size=max(1.0, size / 3.0))
        _marker(f"{tag}_blast", p, f, "blast", CM, size=size)
        if standins:
            _puff(tag + "_blast", p + Z * size * 0.3, f + 1, size * 1.1, fps, CS, rgb=(0.16, 0.15, 0.15),
                  life=float(e.get("smoke", 6.0)), wind=(0.6, 0.2, 1.6), peak=0.7)

    for e in [e for e in events if e.get("kind") == "splash"]:
        p = _point(e["at"], e["t"], ctx) + Vector(e.get("off") or (0.0, 0.0, 0.0))
        _splash(e["id"], p, bl.frame(e["t"]), float(e.get("calibre", 380.0)) / 88.0, fps, CS if standins else None, CM)

    end_t = max([s_["t1"] for s_ in shots] or [0.0])
    for e in [e for e in events if e.get("kind") == "burn"]:
        tag = e["id"]
        size = float(e.get("size", 2.4))
        t1 = min(end_t, e["t"] + float(e.get("dur", 1e9)))
        _marker(f"{tag}_burn", _point(e["at"], e["t"], ctx), bl.frame(e["t"]), "burn", CM, size=size,
                until=round(t1, 2))
        if standins:
            k, ti = 0, e["t"]
            while ti < t1 and k < 80:                           # a chain of rising puffs stands in for the column
                p = _point(e["at"], ti, ctx)
                _puff(f"{tag}_burn{k:02d}", p + Z * 0.3, bl.frame(ti), size * rng.uniform(0.8, 1.25), fps, CS,
                      rgb=(0.10, 0.10, 0.10), life=7.0, wind=(0.9 + rng.uniform(-0.2, 0.2), 0.3, 2.3), peak=0.62)
                ti += 0.7
                k += 1

    deltas.write()
    ctx.extra.update(extra)
    ctx.events = events
    n = dict(fire=0, hit=0, burst=0, blast=0, burn=0, splash=0)
    for e in events:
        n[e.get("kind")] = n.get(e.get("kind"), 0) + 1
    for (gun_, s0, s1), rows in long_rounds.items():     # one line a gun and stretch of shots, not one a round
        ts, airs = [r[1] for r in rows], [r[2] for r in rows]
        print(f"fx: {len(rows)} round(s) of {gun_} ({', '.join(r[0] for r in rows)}, fired at "
              + (f"{ts[0]:.2f} s" if len(rows) == 1 else f"{min(ts):.2f}-{max(ts):.2f} s") + ") "
              + ("is" if len(rows) == 1 else "are") + f" in the air for {max(airs):.1f} s, through {s0}-{s1}: the real "
              "flight at that range, and any shot that looks that way sees them pass. \"round\": false on the event "
              "shows the gun firing without its round.")
    print("fx: " + ", ".join(f"{v} {k}" for k, v in n.items() if v) + f"; {len(C.objects)} effect objects, "
          f"{len(CS.objects)} stand-in puffs, {len(CM.objects)} markers" if events else "fx: no events in the plan")
    return events, extra


def standins(render=True):
    """Show or hide the stand-in smoke in renders (hide it once the real smoke is in)."""
    c = bpy.data.collections.get("FX_standin")
    if c:
        c.hide_render = not render
