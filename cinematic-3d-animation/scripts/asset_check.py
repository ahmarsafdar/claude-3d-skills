"""Inspects a 3D model before it goes into a film, and scores it on the user's 100-point scale
(references/asset-quality.md). Run it on every downloaded candidate, and on every model built for a film: a model
made here must pass the same bar.

    blender -b --factory-startup -P asset_check.py -- MODEL [--size 0.66] [--rig] [--sheet turnaround.jpg]
                                [--visual proportions=14,details=8,materials=6,lighting=4] [--out card.json]

MODEL: .glb .gltf .fbx .obj .usd/.usdz/.usdc .stl or .blend (every object in it). --size: its real size in metres
(the longest side), to check the scale. --rig: it must deform (a character or an animal).

Measured, 62.5 of the 100 points:
  geometry   15  n-gons, non-manifold edges, loose parts, zero-area faces, doubled vertices, curved surfaces
                 shaded flat (as render_guard.py). glTF files split vertices at every UV seam and hard edge, so a
                 glTF is welded (on a copy) before holes are counted, and its splits are not counted as doubles.
                 Triangles are not a fault: glTF and most downloads come triangulated.
  textures   15  the largest base-colour map (4K+ 15, 2K 12, 1K 8, under 4, flat colours 2), missing images
  materials  7.5 the PBR inputs fed by maps: base colour, roughness or metallic, normal
  UVs        10  every mesh mapped, no zero-area UV faces, an even texel density
  polygons    5  triangles: 2k-1.5M 5, under 2k 3 (blocky in close-up), over 1.5M 2, over 5M 0
  rigging     5  with --rig: an armature whose weights cover the mesh; without --rig: 5
  file        5  textures found or packed, objects and materials named (not Cube.012, Material.001, Object_7), the
                 real scale (with --size)
Judged by eye from the sheet, 37.5 points, given with --visual (otherwise they stay open and the total is a range):
  proportions 15, details 10, materials 7.5 (do they read as the real thing: wear, roughness, reflections),
  lighting 5 (it holds up under the cold low light too, nothing baked in).
The sheet, 3 x 3: front, right, back, left, top, bottom and three-quarter views (orthographic, so proportions are
true) under a three-light studio, a wireframe, and a view under one cold low light. Look at every tile, then enter
the four judgements. Bands: 90+ excellent; 80-89 very good (fine for close-ups); 65-79 average (fix it first, or
use it small); under 65 poor (pass on it, or build the model).
"""
import bpy, bmesh, json, math, os, re, subprocess, sys, tempfile
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv:
    sys.exit(__doc__)
MODEL, opts, i = os.path.abspath(argv[0]), {}, 1
while i < len(argv):
    if argv[i] == "--rig":
        opts["rig"] = True
        i += 1
    else:
        opts[argv[i][2:]] = argv[i + 1]
        i += 2

# ------------------------------------------------------------------------------------------------ load
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
ext = os.path.splitext(MODEL)[1].lower()
if ext in (".glb", ".gltf"):
    # glTF splits vertices along every UV seam: merged on import, so doubled vertices and open edges are real ones
    bpy.ops.import_scene.gltf(filepath=MODEL, merge_vertices=True)
elif ext == ".fbx":
    bpy.ops.import_scene.fbx(filepath=MODEL)
elif ext == ".obj":
    bpy.ops.wm.obj_import(filepath=MODEL)
elif ext in (".usd", ".usdz", ".usdc", ".usda"):
    bpy.ops.wm.usd_import(filepath=MODEL)
elif ext == ".stl":
    bpy.ops.wm.stl_import(filepath=MODEL)
elif ext == ".blend":
    with bpy.data.libraries.load(MODEL, link=False) as (src, dst):
        dst.objects = list(src.objects)
    for o in dst.objects:
        if o is not None and o.name not in sc.collection.all_objects:
            sc.collection.objects.link(o)
else:
    sys.exit(f"asset_check: can't read {ext} files")
bpy.context.view_layer.update()
meshes = [o for o in sc.objects if o.type == "MESH"]
if not meshes:
    sys.exit("asset_check: no meshes in " + MODEL)
dg = bpy.context.evaluated_depsgraph_get()

# ------------------------------------------------------------------------------------------------ measure
notes = {k: [] for k in ("geometry", "textures", "materials", "uvs", "polygons", "rigging", "file")}
tris = quads = ngons = nonman = boundary = loose = zero = doubles = 0
soft = soft_hard = 0
uv_missing, uv_zero, dens = [], 0, []
faces_total = 0
for o in meshes:
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    dbl = len(bmesh.ops.find_doubles(bm, verts=bm.verts, dist=1e-6)["targetmap"])
    if ext in (".glb", ".gltf"):
        # glTF splits vertices at every UV seam and hard edge: weld them (on this copy only) before counting holes
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    else:
        doubles += dbl
    for f in bm.faces:
        n = len(f.verts)
        tris += n == 3
        quads += n == 4
        ngons += n > 4
        zero += f.calc_area() < 1e-12
    nonman += sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
    boundary += sum(1 for e in bm.edges if e.is_boundary)
    loose += sum(1 for v in bm.verts if not v.link_edges) + sum(1 for e in bm.edges if not e.link_faces)
    bm.free()
    faces_total += len(me.polygons)
    # flat-shaded curves: gently angled edges (3-30 degrees) shaded hard
    npoly = len(me.polygons)
    if npoly >= 8 and not me.has_custom_normals:
        sm = np.zeros(npoly, bool)
        me.polygons.foreach_get("use_smooth", sm)
        ledge = np.zeros(len(me.loops), np.int32)
        me.loops.foreach_get("edge_index", ledge)
        ltot = np.zeros(npoly, np.int32)
        me.polygons.foreach_get("loop_total", ltot)
        lpoly = np.repeat(np.arange(npoly, dtype=np.int32), ltot)
        cnt = np.bincount(ledge, minlength=len(me.edges))
        order = np.argsort(ledge, kind="stable")
        starts = np.concatenate(([0], np.cumsum(cnt)[:-1]))
        man = np.nonzero(cnt == 2)[0]
        p1, p2 = lpoly[order[starts[man]]], lpoly[order[starts[man] + 1]]
        pn = np.zeros(npoly * 3, np.float32)
        me.polygons.foreach_get("normal", pn)
        pn = pn.reshape(-1, 3)
        ang = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", pn[p1], pn[p2]), -1, 1)))
        s = (ang > 3) & (ang < 30)
        h = ~sm[p1] | ~sm[p2]
        sh = me.attributes.get("sharp_edge")
        if sh is not None and sh.domain == "EDGE":
            a = np.zeros(len(me.edges), bool)
            sh.data.foreach_get("value", a)
            h |= a[man]
        soft += int(s.sum())
        soft_hard += int((s & h).sum())
    # UVs: mapped, zero-area UV faces, texel density per face (UV area / surface area)
    if not me.uv_layers:
        uv_missing.append(o.name)
        continue
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    if not nt:
        continue
    lt = np.zeros(nt * 3, np.int32)
    me.loop_triangles.foreach_get("loops", lt)
    vt = np.zeros(nt * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", vt)
    uv = np.zeros(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)[lt].reshape(nt, 3, 2)
    co = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)[vt].reshape(nt, 3, 3)
    sx = np.array(o.matrix_world.to_scale())
    co = co * sx
    a3 = 0.5 * np.linalg.norm(np.cross(co[:, 1] - co[:, 0], co[:, 2] - co[:, 0]), axis=1)
    e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    a2 = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    real = a3 > 1e-12
    uv_zero += int(((a2 < 1e-12) & real).sum())
    good = real & (a2 > 1e-12)
    if good.any():
        dens.append((np.sqrt(a2[good] / a3[good]), a3[good]))

tri_count, allco = 0, []
for o in meshes:
    oe = o.evaluated_get(dg)
    m = oe.to_mesh()
    tri_count += sum(len(p.vertices) - 2 for p in m.polygons)
    if not o.hide_render and len(m.vertices):
        c = np.zeros(len(m.vertices) * 3)
        m.vertices.foreach_get("co", c)
        mw = oe.matrix_world
        allco.append(c.reshape(-1, 3) @ np.array(mw.to_3x3()).T + np.array(mw.translation))
    oe.to_mesh_clear()
allco = np.concatenate(allco) if allco else np.zeros((1, 3))
# the bulk of the model (0.2-99.8 percentile of its vertices) frames the sheet and sets the size: a few stray
# vertices far out (the capsule kit's kid had some) would shrink the model in every view and skew the scale check
lo_np, hi_np = np.percentile(allco, 0.2, axis=0), np.percentile(allco, 99.8, axis=0)
full = allco.max(0) - allco.min(0)

# geometry: start at 15, take off for what's broken
geo = 15.0
nf = max(1, tris + quads + ngons)
ngon_share, tri_share = ngons / nf, tris / nf
if ngon_share > 0.05:
    geo -= 3 if ngon_share > 0.2 else 1.5
    notes["geometry"].append(f"n-gons {ngon_share:.0%} of faces")
if nonman:
    geo -= min(4, 1 + nonman / 200)
    notes["geometry"].append(f"{nonman} non-manifold edges")
if loose:
    geo -= min(2, 0.5 + loose / 500)
    notes["geometry"].append(f"{loose} loose vertices or edges")
if zero:
    geo -= min(2, 0.5 + zero / 200)
    notes["geometry"].append(f"{zero} zero-area faces")
if doubles:
    geo -= min(2, 0.5 + doubles / 1000)
    notes["geometry"].append(f"{doubles} doubled vertices")
if soft >= 24 and soft_hard >= 0.5 * soft:
    geo -= 3
    notes["geometry"].append(f"curved surfaces shaded flat ({soft_hard} of {soft} soft edges hard)")
notes["geometry"].append(f"quads {quads / nf:.0%}, triangles {tri_share:.0%}, open edges {boundary}")
geo = max(0.0, geo)

# textures and materials
mats = {s.material for o in meshes for s in o.material_slots if s.material}
images, missing, pbr = {}, [], []


def upstream_images(sock, seen=None):
    """Image textures that feed a socket, through any nodes in between (Normal Map, mix, groups' outsides)."""
    seen = seen or set()
    out = []
    for link in sock.links:
        n = link.from_node
        if n.name in seen:
            continue
        seen.add(n.name)
        if n.type == "TEX_IMAGE" and n.image:
            out.append(n.image)
        for s in n.inputs:
            out += upstream_images(s, seen)
    return out


for m in mats:
    if not m.node_tree:                                  # Blender 5: materials always use nodes
        pbr.append((m.name, 0))
        continue
    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            img = n.image
            images[img.name] = img
            ok = img.packed_file is not None or (img.filepath and os.path.exists(bpy.path.abspath(img.filepath))) \
                or img.source == "GENERATED" or img.has_data
            if not ok:
                missing.append(img.name)
    if bsdf:
        fed = {k: bool(upstream_images(bsdf.inputs[k])) for k in ("Base Color", "Roughness", "Metallic", "Normal")
               if k in bsdf.inputs}
        pbr.append((m.name, int(fed.get("Base Color", 0)) + int(fed.get("Roughness", 0) or fed.get("Metallic", 0)) +
                    int(fed.get("Normal", 0))))
    else:
        pbr.append((m.name, 0))
base_sizes = []
for m in mats:
    if m.node_tree:
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf and "Base Color" in bsdf.inputs:
            base_sizes += [max(img.size) for img in upstream_images(bsdf.inputs["Base Color"])]
top = max(base_sizes or [max(img.size) for img in images.values()] or [0])
tex = 2.0 if not top else 15.0 if top >= 4096 else 12.0 if top >= 2048 else 8.0 if top >= 1024 else 4.0
if missing:
    tex = 0.0
    notes["textures"].append(f"missing images: {', '.join(missing[:6])}")
notes["textures"].append(f"{len(images)} images, largest base colour {top or 'none (flat colours)'} px")
best = sorted(p for _, p in pbr)
mat_auto = 7.5 * (sum(best) / (3 * len(best))) if best else 0.0
notes["materials"].append(f"{len(mats)} materials; PBR inputs fed by maps (of 3): " +
                          ", ".join(f"{n} {p}" for n, p in sorted(pbr, key=lambda t: t[1])[:6]))

# UVs
uvs = 10.0
if uv_missing:
    uvs -= min(10, 10 * len(uv_missing) / len(meshes) + 2)
    notes["uvs"].append(f"no UVs on {', '.join(uv_missing[:6])}")
if uv_zero:
    uvs -= min(3, 1 + uv_zero / max(1, faces_total) * 20)
    notes["uvs"].append(f"{uv_zero} faces with no UV area (texture smeared there)")
if dens:
    d = np.concatenate([x for x, _ in dens])
    w = np.concatenate([y for _, y in dens])
    mean = np.average(d, weights=w)
    cv = math.sqrt(np.average((d - mean) ** 2, weights=w)) / mean if mean else 0
    if cv > 0.6:
        uvs -= 3 if cv > 1.2 else 1.5
    notes["uvs"].append(f"texel density spread {cv:.2f} (under 0.6 even; high: stretched or uneven UVs)")
uvs = max(0.0, uvs)

# polygons
polys = 5.0 if 2000 <= tri_count <= 1500000 else 3.0 if tri_count < 2000 else 2.0 if tri_count <= 5000000 else 0.0
notes["polygons"].append(f"{tri_count} triangles")

# rigging
arms = [o for o in sc.objects if o.type == "ARMATURE"]
rigged = [o for o in meshes if any(md.type == "ARMATURE" and md.object for md in o.modifiers)]
if opts.get("rig"):
    if not arms or not rigged:
        rig = 0.0
        notes["rigging"].append("no armature deforming the mesh")
    else:
        bones = {b.name for a in arms for b in a.data.bones}
        tot = cov = 0
        for o in rigged:
            idx = {g.index for g in o.vertex_groups if g.name in bones}
            for v in o.data.vertices:
                tot += 1
                cov += any(g.group in idx and g.weight > 0 for g in v.groups)
        share = cov / max(1, tot)
        rig = 5.0 if share >= 0.98 else 3.0 if share >= 0.9 else 1.0
        notes["rigging"].append(f"{sum(len(a.data.bones) for a in arms)} bones, {share:.1%} of vertices weighted")
else:
    rig = 5.0
    notes["rigging"].append("not needed (static)" + (f"; it has {len(arms)} armature(s)" if arms else ""))

# file organisation and scale
fil = 5.0
default = re.compile(r"^(Cube|Sphere|Cylinder|Plane|Circle|Cone|Torus|Object|Mesh|mesh|Material|Node|defaultMaterial)"
                     r"([._]?\d+)?$")
bad_names = [o.name for o in meshes if default.match(o.name)] + [m.name for m in mats if default.match(m.name)]
if bad_names and len(bad_names) >= 0.5 * (len(meshes) + len(mats)):
    fil -= 1.5
    notes["file"].append(f"default names: {', '.join(bad_names[:5])}")
if missing:
    fil -= 2
lo, hi = Vector(lo_np.tolist()), Vector(hi_np.tolist())
dims = hi - lo
longest = max(dims)
if full.max() > 1.5 * max(longest, 1e-9):
    geo = max(0.0, geo - 2)
    notes["geometry"].append(f"stray geometry far from the model (it spans {full.max():.3g} m, the model "
                             f"{longest:.3g} m): find and delete it")
if "size" in opts:
    want = float(opts["size"])
    ratio = longest / want if want else 0
    if not 0.5 <= ratio <= 2.0:
        fil -= 1.5
        notes["file"].append(f"scale: {longest:.3g} m long where {want:g} m is real ({ratio:.2g}x): rescale it")
notes["file"].append(f"{len(meshes)} meshes, size {dims.x:.3g} x {dims.y:.3g} x {dims.z:.3g} m")
fil = max(0.0, fil)

auto = dict(geometry=geo, textures=tex, materials_maps=mat_auto, uvs=uvs, polygons=polys, rigging=rig, file=fil)
visual_max = dict(proportions=15, details=10, materials=7.5, lighting=5)
visual = {}
for kv in (opts.get("visual") or "").split(","):
    if "=" in kv:
        k, v = kv.split("=")
        if k.strip() in visual_max:
            visual[k.strip()] = min(float(v), visual_max[k.strip()])
got = sum(auto.values()) + sum(visual.values())
open_pts = sum(m for k, m in visual_max.items() if k not in visual)
band = lambda s: "excellent" if s >= 90 else "very good" if s >= 80 else "average" if s >= 65 else "poor"
print(f"\n{os.path.basename(MODEL)}: measured {sum(auto.values()):.1f} of 62.5")
for k, v in auto.items():
    mx = dict(geometry=15, textures=15, materials_maps=7.5, uvs=10, polygons=5, rigging=5, file=5)[k]
    key = "materials" if k == "materials_maps" else k
    print(f"  {k:15s} {v:4.1f} / {mx:<4g} {'; '.join(notes.get(key, []))}")
for k, mx in visual_max.items():
    print(f"  {k + ' (eye)':15s} {visual[k]:4.1f} / {mx:<4g}" if k in visual else f"  {k + ' (eye)':15s}  -   / {mx:<4g} "
          f"judge it on the sheet")
if open_pts:
    print(f"total: {got:.1f} so far, {got:.1f}-{got + open_pts:.1f} once the {open_pts:g} points by eye are given")
else:
    print(f"total: {got:.1f} / 100: {band(got)}")

# ------------------------------------------------------------------------------------------------ sheet
if "sheet" in opts:
    r = sc.render
    r.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 16
    r.resolution_x = r.resolution_y = 384
    r.resolution_percentage = 100
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGB"
    r.use_stamp, r.use_stamp_note = True, True
    for attr in dir(r):
        if attr.startswith("use_stamp_") and attr != "use_stamp_note" and isinstance(getattr(r, attr), bool):
            setattr(r, attr, False)
    r.stamp_font_size = 16
    world = bpy.data.worlds.new("AC_world")
    if not world.node_tree:                                  # Blender 4: nodes must be switched on
        world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    sc.world = world
    centre, radius = (lo + hi) / 2, max(dims.length / 2, 1e-3)
    suns = []

    def sun(name, rot, energy, colour=(1, 1, 1)):
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy, ld.color, ld.angle = energy, colour, math.radians(8)
        ob = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(ob)
        ob.rotation_euler = [math.radians(a) for a in rot]
        suns.append(ob)
        return ob
    studio = [sun("Key", (50, 0, -35), 3.5), sun("Fill", (65, 0, 70), 1.0), sun("Rim", (60, 0, 160), 2.5)]
    cold = sun("Cold", (100, 0, 20), 1.8, (0.55, 0.7, 1.0))
    cd = bpy.data.cameras.new("AC_cam")
    cd.type, cd.ortho_scale = "ORTHO", radius * 2.2
    cd.clip_start, cd.clip_end = 0.001 * radius, radius * 20
    cam = bpy.data.objects.new("AC_cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    views = [("front", 0, 5), ("right", 90, 5), ("back", 180, 5), ("left", 270, 5), ("top", 0, 89.9),
             ("bottom", 0, -89.9), ("three-quarter", 35, 25), ("wireframe", 35, 25), ("cold low light", -30, 2)]
    tmp = tempfile.mkdtemp(prefix="asset_check_")
    for k, (name, az, el) in enumerate(views):
        a, e = math.radians(az - 90), math.radians(el)
        d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        cam.location = centre + d * radius * 6
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        for s in studio:
            s.hide_render = name == "cold low light"
        cold.hide_render = name != "cold low light"
        bg.inputs[0].default_value = (0.02, 0.025, 0.035, 1) if name == "cold low light" else (0.18, 0.18, 0.19, 1)
        wire = []
        if name == "wireframe":
            r.engine = "BLENDER_WORKBENCH"
            for o in meshes:
                md = o.modifiers.new("AC_wire", "WIREFRAME")
                md.thickness, md.use_relative_offset = radius * 0.004, False
                wire.append((o, md))
        r.stamp_note_text = name
        r.filepath = os.path.join(tmp, f"v_{k:02d}.png")
        bpy.ops.render.render(write_still=True)
        for o, md in wire:
            o.modifiers.remove(md)
        r.engine = "BLENDER_EEVEE"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", os.path.join(tmp, "v_%02d.png"), "-vf",
                    "format=rgb24,tile=3x3:padding=4:color=white", "-frames:v", "1", "-q:v", "2",
                    os.path.abspath(opts["sheet"])], check=True)
    print("sheet:", opts["sheet"], "(front, right, back / left, top, bottom / three-quarter, wireframe, cold low light)")

if "out" in opts:
    json.dump(dict(model=MODEL, measured=auto, measured_total=sum(auto.values()), visual=visual,
                   total=got if not open_pts else None, range=[got, got + open_pts], band=band(got) if not open_pts
                   else None, notes=notes, triangles=tri_count, size_m=[dims.x, dims.y, dims.z]),
              open(opts["out"], "w"), indent=1)
    print("wrote", opts["out"])
