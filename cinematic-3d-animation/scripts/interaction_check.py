"""Checks the characters' interactions from every side. The user's rule: every interaction "polished from every
side", with "a great context according to the video", and no 3D objects overlapping. It gives a sheet of each
interaction moment seen from six sides, measures contact between a body part and what it touches, checks planted
feet, and finds every place where surfaces pass through each other (the body, its clothes, the props), frame by
frame.

    blender -b scene.blend --factory-startup -P interaction_check.py -- sheet OUT.jpg --at TARGET@FRAME [--at ...]
                 [--size 360] [--radius 0.6]
    blender -b scene.blend --factory-startup -P interaction_check.py -- contact --pair RIG:BONE=OBJECT [--pair ...]
                 [--frames 1955-2014] [--skin 0.012] [--out contact.json]
    blender -b scene.blend --factory-startup -P interaction_check.py -- feet --rig RIG --floor OBJECT[,OBJECT]
                 [--frames 1-4182] [--out feet.json]
    blender -b scene.blend --factory-startup -P interaction_check.py -- clip --rig RIG [--with OBJECT[,OBJECT]]
                 [--frames 486-565] [--step 2] [--min 6] [--out clip.json] [--sheet clip.jpg]

sheet: one row per --at moment. TARGET is an object (with its child meshes), or a rig's bone as RIG:BONE. Each row has
  six stills around it at that frame: front (from the shot camera's side), right, back, left, from above, and a low
  three-quarter view. They are framed --radius metres around the target, in solid shading with cavity, shadows and
  outlines. A view whose camera would stand behind a wall (geometry over 3 x radius across, never the character or a
  prop) moves in front of the wall with a wider lens, like a camera inside the cabin. A side with a wall within 8 cm
  of the target is stamped "against a wall": no camera fits there, and no audience sees it. Each view also cuts away
  whatever still blocks its line of sight, up to 0.5 x radius in front of the target (the camera's near clip). Contact, grip, clipping, an unfinished back and floating
  parts show from angles the shot cameras never use. The frame and the side are burned into each still. Look at
  every row. On the deep-sea film the sheet of the lever grips (B06, E06) showed the fingers on the switch from the
  side and from above in about 40 s.
contact: each --pair is RIG:BONE=OBJECT. The bone and every bone under it (the fingers, for a wrist), sampled along
  their length, are measured against OBJECT's surface (it and its child meshes) on every frame where it renders.
  A point counts as inside by ray parity, so flipped normals don't fool it.
    TOUCH  the closest flesh within 1 cm of the surface (--skin: how far the skin sits from the bone, 1.2 cm for
           fingers)
    FLOAT  1-8 cm off for 4+ frames, holding steady (within 1.5 cm): a hand that should grip, floating. A hand
           reaching in or pulling away changes distance, and isn't flagged.
    CLIP   a bone more than 1 cm inside the object for 2+ frames: fingers through the handle
  It prints the frames of each TOUCH spell, so you can see when the contact starts and ends.
feet: each foot of RIG (the bones named foot or ball, with every bone under them) against the floor objects.
  A foot counts as planted while it moves under 0.6 cm a frame (at 30 fps; scaled with the frame rate). Its height
  above the floor is compared with its own usual planted height (the median of its planted frames):
    FLOAT  more than 2 cm above it for 3+ frames
    SINK   more than 2 cm below it (into the floor) for 3+ frames
    SKATE  at planted height but sliding 1-4 cm a frame for 3+ frames
clip: 3D objects passing through each other (the user, 2026-11-15: "avoid these kind of mistake or overlapping of 3d
  object"). On every checked frame the character's deformed meshes are tested triangle against triangle (Blender's
  BVH overlap: where two surfaces cross):
    SELF     the body against itself, part by part: a hand through the other hand, crossed forearms merging, a hand
             sunk into a shin. Parts that share skin, or are one part away from it (armpit, elbow, knee folds), and
             fingers within one hand are left alone. Reported by body part ("left forearm x right forearm").
    GARMENT  each piece of clothing against the body: an arm through the fur, a knee through a kilt hem (twice
             --min, because clothes graze the skin). Eyes, brows, lashes, hair, teeth and tongue sit in the body by
             design and are skipped.
    PROP     each prop near the character (meshes under 3 m whose box meets his, and every --with object) against
             the body and the clothes: a spindle through the palms, a stick through a sleeve.
  A crossing counts in view when the shot camera sees one of its points (in the frame, nothing in front): those are
  the faults ("!!"); hidden ones (under the clothes, behind him) are listed without "!!". A fault seen every few
  checked frames is one spell. --min: crossing triangles before a frame counts (6). --step: check every Nth frame.
  --sheet renders the worst in-view moments from six sides (the sheet mode's views), labelled with the fault.
  Measured on the fire film's review copy (2026-11-15, about 4 s a checked frame): A03's hand drill: the spindle
  through his fingers (899 crossing triangles, in view on 19 of 20 checked frames), left hand through right hand
  (338), forearms crossing, the fur pelt through his arms (617), the kilt hem through his thighs; H06's knee hug:
  left forearm through right forearm (344, in view on 15 of 16), hands sunk into the shins, the pelt through his
  thigh (841). Every overlap the user had screenshotted was found. The stills had missed them, and `contact`
  called the spindle through his palms touching: it follows the bones, which sit inside the fingers.
Fix what's flagged in the scene or the build script (a grip target, an IK pole, a CONSTANT key at the hand-off, a
foot-plant key, a pose with clearance, a garment offset), then run it again. Deliberate flags (a hop, a slide on
purpose) go in the report.
"""
import bpy, json, math, os, re, subprocess, sys, tempfile
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv or argv[0] not in ("sheet", "contact", "feet", "clip"):
    sys.exit(__doc__)
MODE, rest = argv[0], argv[1:]
opts, multi, pos = {}, {"at": [], "pair": []}, []
i = 0
while i < len(rest):
    a = rest[i]
    if a.startswith("--"):
        k, v = a[2:], rest[i + 1]
        i += 2
        if k in multi:
            multi[k].append(v)
        else:
            opts[k] = v
        continue
    pos.append(a)
    i += 1

sc = bpy.context.scene
FPS = sc.render.fps / sc.render.fps_base


def frames():
    if "frames" in opts:
        a, _, b = opts["frames"].partition("-")
        return range(int(a), int(b or a) + 1)
    return range(sc.frame_start, sc.frame_end + 1)


def renders(o):
    if o.hide_render:
        return False
    v = o.get("vis")
    try:
        return v is None or float(v) > 0.05
    except (TypeError, ValueError):
        return True


def meshes_of(o):
    return [o] if o.type == "MESH" else [c for c in o.children_recursive if c.type == "MESH"]


def world_bvh(objs):
    """One BVH of the objects' evaluated meshes in world space, or None if nothing renders."""
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in objs:
        if not renders(o):
            continue
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        try:
            base, mw = len(verts), oe.matrix_world
            verts += [mw @ v.co for v in me.vertices]
            polys += [tuple(base + k for k in p.vertices) for p in me.polygons]
        finally:
            oe.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None


def animated(o):
    while o is not None:
        ad = o.animation_data
        if (ad and (ad.action or len(ad.drivers))) or len(o.constraints) or o.parent_type == "BONE":
            return True
        o = o.parent
    return False


def inside(bvh, p):
    """Ray parity along two directions: inside only if both say so (robust to flipped normals on closed meshes)."""
    votes = 0
    for d in (Vector((0.0, 0.0, 1.0)), Vector((0.5773, 0.5773, 0.5773))):
        o, hits = p.copy(), 0
        for _ in range(24):
            loc, nrm, idx, dist = bvh.ray_cast(o, d)
            if loc is None:
                break
            hits += 1
            o = loc + d * 1e-4
        votes += hits % 2
    return votes == 2


def bone_points(rig, name):
    pb0 = rig.pose.bones.get(name)
    if pb0 is None:
        sys.exit(f"no bone {name} in {rig.name}")
    mw = rig.matrix_world
    pts = []
    for pb in [pb0] + list(pb0.children_recursive):
        if pb.length < 1e-5:
            continue
        for t in (0.0, 0.5, 1.0):
            pts.append(mw @ pb.head.lerp(pb.tail, t))
    return pts


def runs(ks, min_len):
    out, cur = [], None
    for k in ks:
        if cur and k == cur[1] + 1:
            cur[1] = k
        else:
            if cur:
                out.append(cur)
            cur = [k, k]
    if cur:
        out.append(cur)
    return [(a, b) for a, b in out if b - a + 1 >= min_len]


report = dict(mode=MODE, file=bpy.data.filepath, rows=[])

# ------------------------------------------------------------------------------------------------ sheet
def render_sheet(out, specs, SIZE=360, RAD=0.6, labels=None):
    """Six stills around each TARGET@FRAME spec, one row per spec, tiled into out (see the docstring)."""
    r = sc.render
    r.engine = "BLENDER_WORKBENCH"
    r.resolution_x = r.resolution_y = SIZE
    r.resolution_percentage, r.pixel_aspect_x, r.pixel_aspect_y = 100, 1, 1
    r.use_border = False
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format = "PNG"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sh.show_cavity, sh.show_shadows, sh.show_object_outline = True, True, True
    sc.display.render_aa = "8"
    r.use_stamp = True
    for attr in dir(r):
        if attr.startswith("use_stamp_") and attr not in ("use_stamp_note",) and \
                isinstance(getattr(r, attr), bool):
            setattr(r, attr, False)
    r.use_stamp_note = True
    r.stamp_font_size = max(12, SIZE // 20)
    markers = [(m, m.camera) for m in sc.timeline_markers]
    shot_cam = {}
    for m, c in markers:
        if c:
            shot_cam[m.frame] = c
    lens, sensor = 50.0, 36.0
    dist = RAD / math.tan(math.atan(sensor / 2 / lens))
    views = (("front", 0, 15), ("right", 90, 15), ("back", 180, 15), ("left", 270, 15), ("above", 30, 75),
             ("low 3/4", 45, 5))
    tmp = tempfile.mkdtemp(prefix="interaction_")
    stills = []

    def near_clip(cam_pos, centre):
        """Cut away whatever blocks the line of sight (a hull, a wall), up to 0.5 x radius in front of the target:
        on the deep-sea film a fixed near clip left the sub's hull filling the front and low views."""
        dg = bpy.context.evaluated_depsgraph_get()
        to = centre - cam_pos
        d, dirv = to.length, to.normalized()
        limit, o, clip = d - 0.5 * RAD, cam_pos.copy(), 0.01
        for _ in range(32):
            left = limit - (o - cam_pos).length
            if left <= 0:
                break
            hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, o, dirv, distance=left)
            if not hit:
                break
            clip = (loc - cam_pos).length + 0.02
            o = loc + dirv * 1e-3
        return max(0.01, d - 1.6 * RAD, min(clip, d - 0.5 * RAD))

    def inside_room(centre, dirv, own):
        """(camera distance along dirv, against a wall): the camera stands in front of the first wall (geometry over
        3 x radius across: a hull, a wall, a floor; never the character or a prop), so it stays inside a cabin
        instead of looking at its outside. A wall within 8 cm leaves no room for a camera on that side."""
        dg = bpy.context.evaluated_depsgraph_get()
        o, gone = centre + dirv * 0.02, 0.02
        for _ in range(64):
            hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, o, dirv, distance=dist - gone)
            if not hit:
                break
            src = ob.original if hasattr(ob, "original") else ob
            w = (loc - centre).length
            if src not in own and max(src.dimensions) > 3 * RAD:
                return (dist, True) if w < 0.11 else (min(dist, w - 0.03), False)
            o, gone = loc + dirv * 1e-3, w + 1e-3
        return dist, False

    for spec in specs:
        target, _, fr = spec.rpartition("@")
        f = int(fr)
        sc.frame_set(f)
        cam_now = next((c for k, c in sorted(shot_cam.items(), reverse=True) if k <= f), sc.camera)
        if ":" in target:
            rn, bn = target.split(":", 1)
            rig = bpy.data.objects[rn]
            pb = rig.pose.bones[bn]
            centre = rig.matrix_world @ pb.head.lerp(pb.tail, 0.5)
            body = {rig} | set(rig.children_recursive) | {m for m in sc.objects for md in getattr(m, "modifiers", [])
                                                           if md.type == "ARMATURE" and md.object == rig}
            own = body | {c for m in body for c in m.children_recursive}
        else:
            o = bpy.data.objects[target]
            corners = [m.matrix_world @ Vector(c) for m in meshes_of(o) for c in m.bound_box] or \
                      [o.matrix_world.translation]
            centre = sum(corners, Vector()) / len(corners)
            own = {o} | set(o.children_recursive)
        front = (cam_now.matrix_world.translation - centre) if cam_now else Vector((0, -1, 0))
        front.z = 0
        if front.length < 1e-6:
            front = Vector((0, -1, 0))
        az0 = math.atan2(front.y, front.x)
        for m, c in markers:                         # markers bound to cameras would switch the camera back
            m.camera = None
        for side, az, el in views:
            a, e = az0 + math.radians(az), math.radians(el)
            dirv = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
            here, walled = inside_room(centre, dirv, own)
            cd = bpy.data.cameras.new("IC_cam")
            cd.lens = max(10.0, (sensor / 2) * here / RAD)  # the same framing from closer: a wider lens
            cd.sensor_width, cd.sensor_fit = sensor, "HORIZONTAL"
            cd.clip_end = here + 3 * RAD
            co = bpy.data.objects.new("IC_cam", cd)
            sc.collection.objects.link(co)
            co.location = centre + dirv * here
            cd.clip_start = near_clip(co.location.copy(), centre)
            co.rotation_euler = (-dirv).to_track_quat("-Z", "Y").to_euler()
            sc.camera = co
            r.stamp_note_text = (f"{target} f{f} {side}" + (" (against a wall)" if walled else "") +
                                 (f"  {labels[spec]}" if labels and spec in labels else ""))
            path = os.path.join(tmp, f"s_{len(stills):04d}.png")
            r.filepath = path
            bpy.ops.render.render(write_still=True)
            stills.append(path)
            bpy.data.objects.remove(co)
            bpy.data.cameras.remove(cd)
        for m, c in markers:
            m.camera = c
        print(f"sheet row: {target} at frame {f}", flush=True)
    rows = len(specs)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", os.path.join(tmp, "s_%04d.png"), "-vf",
                    f"tile=6x{rows}:padding=4:color=white", "-frames:v", "1", "-q:v", "2", os.path.abspath(out)],
                   check=True)
    print(f"sheet: {out} ({rows} rows: front, right, back, left, above, low 3/4)")


# ------------------------------------------------------------------------------------------------ contact
if MODE == "contact":
    SKIN = float(opts.get("skin", 0.012))
    if not multi["pair"]:
        sys.exit("contact needs --pair RIG:BONE=OBJECT")
    for spec in multi["pair"]:
        left, _, obj_name = spec.partition("=")
        rig_name, _, bone = left.partition(":")
        rig, obj = bpy.data.objects.get(rig_name), bpy.data.objects.get(obj_name)
        if rig is None or obj is None:
            sys.exit(f"{spec}: no object {rig_name if rig is None else obj_name}")
        objs = meshes_of(obj)
        moving = any(animated(o) for o in objs)
        bvh, per = None, {}
        for f in frames():
            sc.frame_set(f)
            if bvh is None or moving:
                bvh = world_bvh(objs)
            if bvh is None:
                continue
            best = None
            for p in bone_points(rig, bone):
                loc, nrm, idx, dist = bvh.find_nearest(p)
                if loc is None:
                    continue
                d = -dist if inside(bvh, p) else dist
                best = d if best is None else min(best, d)
            if best is not None:
                per[f] = best
        state = {f: ("CLIP" if d < -0.01 else "TOUCH" if d <= SKIN + 0.01 else "NEAR" if d <= SKIN + 0.08 else "FAR")
                 for f, d in per.items()}
        flags = []
        for a, b in runs([f for f in sorted(state) if state[f] == "CLIP"], 2):
            deep = -min(per[f] for f in range(a, b + 1))
            flags.append(dict(kind="CLIP", frames=[a, b], depth_cm=round(deep * 100, 1)))
        for a, b in runs([f for f in sorted(state) if state[f] == "NEAR"], 4):
            gaps = [per[f] - SKIN for f in range(a, b + 1)]
            if max(gaps) - min(gaps) < 0.015:
                flags.append(dict(kind="FLOAT", frames=[a, b], gap_cm=round(sum(gaps) / len(gaps) * 100, 1)))
        touch = runs([f for f in sorted(state) if state[f] == "TOUCH"], 1)
        row = dict(pair=spec, frames_measured=len(per), touch=[list(t) for t in touch], flags=flags)
        report["rows"].append(row)
        print(f"{'!!' if flags else '  '} {spec}: {len(per)} frames, touching " +
              (", ".join(f"{a}-{b}" for a, b in touch) or "never") +
              ("  " + " | ".join(f"{x['kind']} {x['frames'][0]}-{x['frames'][1]} " +
                                 (f"{x['depth_cm']} cm inside" if x["kind"] == "CLIP" else f"{x['gap_cm']} cm off")
                                 for x in flags) if flags else ""), flush=True)

# ------------------------------------------------------------------------------------------------ feet
elif MODE == "feet":
    rig = bpy.data.objects.get(opts.get("rig", ""))
    floors = [bpy.data.objects[n] for n in opts.get("floor", "").split(",") if n in bpy.data.objects]
    if rig is None or not floors:
        sys.exit("feet needs --rig RIG and --floor OBJECT[,OBJECT]")
    floor_objs = [m for o in floors for m in meshes_of(o)]
    moving = any(animated(o) for o in floor_objs)
    tops = [b.name for b in rig.data.bones if re.search(r"foot|ball", b.name, re.I) and not
            (b.parent and re.search(r"foot|ball", b.parent.name, re.I))]
    SCALE = 30.0 / FPS
    PLANT, SLIDE = 0.006 * SCALE, (0.01 * SCALE, 0.04 * SCALE)
    hist = {n: {} for n in tops}
    bvh = None
    for f in frames():
        sc.frame_set(f)
        if bvh is None or moving:
            bvh = world_bvh(floor_objs)
        if bvh is None:
            continue
        for n in tops:
            low = None
            for p in bone_points(rig, n):
                loc, nrm, idx, dist = bvh.ray_cast(p + Vector((0, 0, 1.0)), Vector((0, 0, -1.0)))
                if loc is not None:
                    h = p.z - loc.z
                    if low is None or h < low[0]:
                        low = (h, p.copy())
            if low:
                hist[n][f] = low
    for n in tops:
        fr = sorted(hist[n])
        speed = {f: math.hypot(hist[n][f][1].x - hist[n][f - 1][1].x, hist[n][f][1].y - hist[n][f - 1][1].y)
                 for f in fr if f - 1 in hist[n]}
        planted = [f for f in fr if f in speed and speed[f] < PLANT]
        if len(planted) < 3:
            print(f"   {rig.name}:{n}: {len(planted)} planted frames over the floor: nothing to compare")
            continue
        hs = sorted(hist[n][f][0] for f in planted)
        base = hs[len(hs) // 2]
        flags = []
        for kind, sel in (("FLOAT", lambda f: hist[n][f][0] > base + 0.02),
                          ("SINK", lambda f: hist[n][f][0] < base - 0.02)):
            for a, b in runs([f for f in planted if sel(f)], 3):
                off = sum(hist[n][f][0] - base for f in range(a, b + 1) if f in hist[n]) / (b - a + 1)
                flags.append(dict(kind=kind, frames=[a, b], off_cm=round(off * 100, 1)))
        skate = [f for f in fr if f in speed and abs(hist[n][f][0] - base) < 0.015 and SLIDE[0] < speed[f] < SLIDE[1]]
        for a, b in runs(skate, 3):
            flags.append(dict(kind="SKATE", frames=[a, b],
                              cm_per_frame=round(max(speed[f] for f in range(a, b + 1)) * 100, 1)))
        report["rows"].append(dict(foot=f"{rig.name}:{n}", planted=len(planted), plant_height_cm=round(base * 100, 1),
                                   flags=flags))
        print(f"{'!!' if flags else '  '} {rig.name}:{n}: {len(planted)} planted frames, planted {base * 100:.1f} cm up" +
              ("  " + " | ".join(f"{x['kind']} {x['frames'][0]}-{x['frames'][1]}" for x in flags) if flags else ""),
              flush=True)


# ------------------------------------------------------------------------------------------------ sheet mode
elif MODE == "sheet":
    if not pos or not multi["at"]:
        sys.exit("sheet needs OUT.jpg and at least one --at TARGET@FRAME")
    render_sheet(pos[0], multi["at"], int(opts.get("size", 360)), float(opts.get("radius", 0.6)))
    report["rows"] = [dict(at=s) for s in multi["at"]]
# ------------------------------------------------------------------------------------------------ clip
elif MODE == "clip":
    rig = bpy.data.objects.get(opts.get("rig", ""))
    if rig is None or rig.type != "ARMATURE":
        sys.exit("clip needs --rig RIG")
    MIN, STEP = int(opts.get("min", 6)), max(1, int(opts.get("step", 1)))
    GMIN = 2 * MIN                                   # clothes graze the skin: a garment needs twice as many
    QUIET = re.compile(r"eye|brow|lash|hair|groom|teeth|tooth|tongue", re.I)   # sit in the body by design
    deformed = [o for o in sc.objects if o.type == "MESH" and
                any(md.type == "ARMATURE" and md.object == rig for md in o.modifiers)]
    if not deformed:
        sys.exit(f"clip: nothing is deformed by {rig.name}")
    body = max(deformed, key=lambda o: len(o.data.vertices))
    char = set(deformed) | {c for c in rig.children_recursive if c.type == "MESH"}
    garments = sorted((o for o in char if o is not body and not QUIET.search(o.name)), key=lambda o: o.name)
    forced = [m for n in (opts.get("with") or "").split(",") if n.strip() in bpy.data.objects
              for m in meshes_of(bpy.data.objects[n.strip()])]
    bones = rig.data.bones
    deform = {b.name for b in bones if b.use_deform}
    _hops = {}

    def hops(a, b):
        """Steps between two bones through the bone tree (2 or fewer: neighbours, like elbow and wrist)."""
        k = (a, b) if a < b else (b, a)
        if k not in _hops:
            up, x, d = {}, bones[a], 0
            while x:
                up[x.name], x, d = d, x.parent, d + 1
            x, d, res = bones[b], 0, 99
            while x:
                if x.name in up:
                    res = up[x.name] + d
                    break
                x, d = x.parent, d + 1
            _hops[k] = res
        return _hops[k]

    def part(name):
        """The hand or the head a bone belongs to: crossings inside one hand (fingers) or one face are left alone."""
        x = bones[name]
        while x:
            if re.search(r"wrist|hand", x.name, re.I) or x.name.lower() == "head":
                return x.name
            x = x.parent
        return None

    PARTS = (("hand", r"wrist|hand|finger|thumb|metacarpal|palm|index|middle|ring|pinky"),
             ("forearm", r"lowerarm|forearm"), ("upper arm", r"upperarm|upper_arm"),
             ("shoulder", r"shoulder|clavicle"), ("thigh", r"upperleg|thigh"), ("shin", r"lowerleg|shin|calf"),
             ("foot", r"foot|toe|ball|heel"), ("head", r"head|jaw|neck|eye|lip|cheek|brow|nose|ear|oris|levator|tongue"),
             ("torso", r"spine|chest|pelvis|hip|root|breast|belly|torso"))

    def coarse(name):
        """A bone's body part, in words: finger3-1.L -> "left hand"."""
        side = "left " if re.search(r"(\.|_)(l|left)$|^left|\.L$", name, re.I) else \
            "right " if re.search(r"(\.|_)(r|right)$|^right|\.R$", name, re.I) else ""
        for label, rx in PARTS:
            if re.search(rx, name, re.I):
                return side + label
        return name

    def world_tris(mesh, mw):
        n = len(mesh.vertices)
        co = np.zeros(n * 3)
        mesh.vertices.foreach_get("co", co)
        m = np.array(mw)
        co = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        mesh.calc_loop_triangles()
        tv = np.zeros(len(mesh.loop_triangles) * 3, np.int32)
        mesh.loop_triangles.foreach_get("vertices", tv)
        return co, tv.reshape(-1, 3)

    def tree(co, tris):
        idx = np.unique(tris)
        return BVHTree.FromPolygons(co[idx].tolist(), np.searchsorted(idx, tris).tolist())

    shot_cam = sorted(((m.frame, m.camera) for m in sc.timeline_markers if m.camera), key=lambda t: t[0])

    def seen(f, pts, dg):
        """How many of the points the shot camera sees: in the frame, and nothing in front of them."""
        cam = next((c for k, c in reversed(shot_cam) if k <= f), sc.camera)
        if cam is None:
            return 0
        cp, n = cam.matrix_world.translation, 0
        for p in pts:
            p = Vector(p)
            v = world_to_camera_view(sc, cam, p)
            if v.z <= 0 or not (0 <= v.x <= 1 and 0 <= v.y <= 1):
                continue
            d = p - cp
            hit, loc, *_ = sc.ray_cast(dg, cp, d.normalized(), distance=d.length + 0.05)
            n += bool(hit and (loc - p).length < 0.02)
        return n

    def sample(co, tris, idx):
        step = max(1, len(idx) // 6)
        return [co[tris[i]].mean(0) for i in idx[::step][:6]]

    fr = frames()
    events, tri_v, tri_bone, bone_list, nverts = {}, None, None, [], -1
    for f in range(fr.start, fr.stop, STEP):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        if not renders(body):
            continue
        be = body.evaluated_get(dg)
        me = be.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
        try:
            co, tv = world_tris(me, be.matrix_world)
            if len(me.vertices) != nverts:            # first frame (or the topology changed): who moves each part
                nverts, names, bone_list, bix = len(me.vertices), {g.index: g.name for g in body.vertex_groups}, [], {}
                vb = np.full(nverts, -1, np.int32)
                for v in me.vertices:
                    best = None
                    for g in v.groups:
                        nm = names.get(g.group)
                        if nm in deform and (best is None or g.weight > best[1]):
                            best = (nm, g.weight)
                    if best:
                        if best[0] not in bix:
                            bix[best[0]] = len(bone_list)
                            bone_list.append(best[0])
                        vb[v.index] = bix[best[0]]
                t = vb[tv]
                tri_bone = np.where(t[:, 0] == t[:, 1], t[:, 0], np.where(t[:, 1] == t[:, 2], t[:, 1], t[:, 0]))
                tri_v = tv
                # parts that share skin are neighbours, and so are their neighbours: the armpit, the inside of an
                # elbow or a knee fold into each other as they bend, and that is the mesh deforming, not a clip
                vr = np.stack([tri_v.ravel(), np.repeat(tri_bone, 3)], 1)
                vr = np.unique(vr[vr[:, 1] >= 0], axis=0)
                adj, start = {}, 0
                for k in range(1, len(vr) + 1):
                    if k == len(vr) or vr[k, 0] != vr[start, 0]:
                        rs = vr[start:k, 1]
                        for a in rs:
                            adj.setdefault(int(a), set()).update(int(b) for b in rs)
                        start = k
                near = {a: set(n).union(*(adj.get(b, set()) for b in n)) for a, n in adj.items()}
        finally:
            be.to_mesh_clear()
        found = []
        regions = {}
        for bi in np.unique(tri_bone):
            if bi < 0:
                continue
            tris = tri_v[tri_bone == bi]
            vco = co[np.unique(tris)]
            regions[int(bi)] = (tree(co, tris), vco.min(0), vco.max(0), tris)
        keys = sorted(regions)
        for x in range(len(keys)):                    # the body against itself, part by part
            for y in range(x + 1, len(keys)):
                A, B = keys[x], keys[y]
                na, nb = bone_list[A], bone_list[B]
                if B in near.get(A, ()) or hops(na, nb) <= 2 or (part(na) and part(na) == part(nb)):
                    continue
                ta, la, ha, tra = regions[A]
                tb, lb, hb, trb = regions[B]
                if (la > hb).any() or (lb > ha).any():
                    continue
                pairs = ta.overlap(tb)
                if len(pairs) >= MIN:
                    ca, cb = sorted((coarse(na), coarse(nb)))
                    found.append(("SELF", f"{ca} x {cb}", len(pairs), sample(co, tra, [p[0] for p in pairs]), na))
        whole = tree(co, tri_v)
        blo, bhi = co.min(0) - 0.02, co.max(0) + 0.02
        surfaces = []
        for g in garments:                            # clothes against the body
            if not renders(g):
                continue
            ge = g.evaluated_get(dg)
            gm = ge.to_mesh()
            try:
                gco, gtv = world_tris(gm, ge.matrix_world)
            finally:
                ge.to_mesh_clear()
            if not len(gtv):
                continue
            tg = tree(gco, gtv)
            surfaces.append((g.name, tg))
            pairs = whole.overlap(tg)
            if len(pairs) >= GMIN:
                bi = int(np.bincount([max(0, int(tri_bone[a])) for a, _ in pairs]).argmax())
                found.append(("GARMENT", f"{g.name} x body", len(pairs),
                              sample(co, tri_v, [p[0] for p in pairs]), bone_list[bi]))
        props = set(forced)                           # props near him: against the body and the clothes
        for o in sc.objects:
            if o.type != "MESH" or o in char or not renders(o) or max(o.dimensions) > 3:
                continue
            c = np.array([tuple(o.matrix_world @ Vector(k)) for k in o.bound_box])
            if (c.min(0) > bhi).any() or (c.max(0) < blo).any():
                continue
            props.add(o)
        for p in sorted(props, key=lambda o: o.name):
            if not renders(p):
                continue
            pe = p.evaluated_get(dg)
            pm = pe.to_mesh()
            try:
                pco, ptv = world_tris(pm, pe.matrix_world)
            finally:
                pe.to_mesh_clear()
            if not len(ptv):
                continue
            tp = tree(pco, ptv)
            pairs = whole.overlap(tp)
            if len(pairs) >= MIN:
                bi = int(np.bincount([max(0, int(tri_bone[a])) for a, _ in pairs]).argmax())
                found.append(("PROP", f"{p.name} x body", len(pairs),
                              sample(co, tri_v, [q[0] for q in pairs]), bone_list[bi]))
            for gname, tg in surfaces:
                pairs = tg.overlap(tp)
                if len(pairs) >= MIN:
                    found.append(("PROP", f"{p.name} x {gname}", len(pairs),
                                  sample(pco, ptv, [q[1] for q in pairs]), None))
        merged = {}
        for kind, what, n, pts, bone in found:            # one row per body-part pair: the biggest crossing wins
            k = (kind, what)
            if k not in merged or n > merged[k][0]:
                merged[k] = (n, pts, bone)
        for (kind, what), (n, pts, bone) in merged.items():
            events.setdefault((kind, what), []).append((f, n, seen(f, pts, dg), bone))
        print(f"clip: frame {f}: " + ("; ".join(f"{k} {w} {v[0]}" for (k, w), v in merged.items()) or "clean"), flush=True)
    rows, worst = [], []
    for (kind, what), ev in sorted(events.items()):
        spells, cur = [], [ev[0]]
        for e in ev[1:]:
            if e[0] - cur[-1][0] <= 3 * STEP:              # a fault seen every few checked frames is one spell
                cur.append(e)
            else:
                spells.append(cur)
                cur = [e]
        spells.append(cur)
        for sp in spells:
            top = max(sp, key=lambda e: e[1])
            vis = sum(1 for e in sp if e[2])
            parts = sorted({e[3] for e in sp if e[3]})
            row = dict(kind=kind, what=what, frames=[sp[0][0], sp[-1][0]], crossings=top[1], seen_frames=vis,
                       checked_frames=len(sp), worst_frame=top[0], bone=top[3], parts=parts)
            rows.append(row)
            if vis:
                worst.append((top[1], row))
            print(f"{'!!' if vis else '  '} {kind} {what}: frames {sp[0][0]}-{sp[-1][0]}, up to {top[1]} crossing "
                  f"triangles, " + (f"in view on {vis} of {len(sp)} checked frames" if vis else
                                    "hidden from the shot camera") +
                  (f" (at {', '.join(parts[:4])}{' ...' if len(parts) > 4 else ''})" if kind != "SELF" and parts
                   else ""), flush=True)
    report["rows"] = rows
    print(f"clip: {sum(1 for r in rows if r['seen_frames'])} crossing(s) in view, "
          f"{sum(1 for r in rows if not r['seen_frames'])} hidden", flush=True)
    if "sheet" in opts and worst:
        worst.sort(key=lambda t: -t[0])
        specs, labels = [], {}
        for _, row in worst[:8]:
            spec = f"{rig.name}:{row['bone'] or 'root'}@{row['worst_frame']}" if row["bone"] else None
            if spec is None or spec in labels:
                continue
            specs.append(spec)
            labels[spec] = f"{row['kind']} {row['what']}"
        if specs:
            render_sheet(opts["sheet"], specs, int(opts.get("size", 320)), float(opts.get("radius", 0.35)), labels)

if "out" in opts:
    json.dump(report, open(bpy.path.abspath(opts["out"]), "w"), indent=1)
    print("wrote", opts["out"])
