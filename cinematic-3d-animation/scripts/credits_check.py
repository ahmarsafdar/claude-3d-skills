"""Which downloaded models are really in the film, so the YouTube credits name exactly those.

assets/CREDITS.md is written when the models are downloaded, so it lists every download. On the electric airliner
film (2026-11-20) six of its 14 CC BY models (a Dash 8, an engine scan, runway lights, a balance scale, an instrument,
a headset) had been replaced by built ones and weren't in a single rendered frame, and the YouTube credits were about
to name them. The other way round is worse: a model in the film but missing from the list is a CC BY credit owed.

    blender -b --factory-startup -P credits_check.py -- PROPS_DIR SCENE.blend [SCENE.blend ...] [--json OUT.json]

PROPS_DIR  the downloads, one .blend per model (the split_props / asset_check layout, e.g. assets/sketchfab/props/P7.blend);
           the file name is the model's tag
SCENE      every scene file the film renders from (scenes/*.blend), not the review or check copies

For each model, its meshes (vertex and face counts; its mesh names unless generic, like Object_3 or defaultMaterial)
and its packed textures (byte size) are looked for in each scene file. A match counts only for objects that render on
some frame: the object and every parent, with hide_render keys read through the action's channelbag (Blender 4.4+),
sampled every 2 frames. A texture counts when a rendering object's material uses it.
  IN FILM  a texture of it, a mesh name of it, or at least half of its distinct meshes, on objects that render
  CHECK    only a few of its meshes' counts match (a 32-sided cylinder or a box matches any model): look at the frames
  NOT IN   nothing of it on any object that renders: leave it out of the credits
A model that renders can still sit outside every camera: the frames column says where to look.
A CHECK with no textures, no names and a small share of meshes is almost always a generic shape the film built
itself: on the airliner, the engineer's pliers and pocket hems matched 2 of the Dash 8's 65 meshes and 1 of the
hangar's 20, in every scene he is in.
Then check each IN FILM model's title, author and licence against https://api.sketchfab.com/v3/models/<uid>
(keyless; authors rename their accounts, so give the display name with the username when they differ).
"""
import bpy, os, sys, re, json, glob
from bpy_extras import anim_utils

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = None
if "--json" in argv:
    i = argv.index("--json")
    OUT = argv[i + 1]
    argv = argv[:i] + argv[i + 2:]
if len(argv) < 2:
    sys.exit(__doc__)
PROPS_DIR, SCENES = argv[0], [os.path.abspath(s) for s in argv[1:]]
GENERIC = re.compile(r"^(Object|Cube|Plane|Cylinder|Sphere|Circle|Mesh|Material|defaultMaterial|default|mesh|node)"
                     r"[ _.#\w]{0,4}$", re.I)
MIN_V = 24


def base(n):
    return re.sub(r"\.\d{3}$", "", n)


# ---- the downloads: mesh counts, distinctive mesh names, packed texture sizes
MODELS = {}
for p in sorted(glob.glob(os.path.join(PROPS_DIR, "*.blend"))):
    tag = os.path.basename(p)[:-6]
    with bpy.data.libraries.load(p, link=False) as (src, dst):
        dst.meshes = list(src.meshes)
        dst.images = list(src.images)
    sigs = {(len(m.vertices), len(m.polygons)) for m in dst.meshes if m is not None and len(m.vertices) >= MIN_V}
    names = {base(m.name) for m in dst.meshes if m is not None and not GENERIC.match(base(m.name))}
    texs = {im.packed_file.size for im in dst.images if im is not None and im.packed_file}
    MODELS[tag] = {"sigs": sigs, "names": names, "texs": texs}
    for m in dst.meshes:
        if m is not None:
            bpy.data.meshes.remove(m)
    for im in dst.images:
        if im is not None:
            bpy.data.images.remove(im)
if not MODELS:
    sys.exit(f"no .blend files in {PROPS_DIR}")


def hide_curve(x):
    ad = x.animation_data
    if not ad or not ad.action:
        return None
    try:
        cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
        curves = cb.fcurves if cb else []
    except AttributeError:                     # before layered actions (Blender < 4.4)
        curves = ad.action.fcurves
    return next((c for c in curves if c.data_path == "hide_render"), None)


def coll_renders(sc):
    """Collections whose objects can render: not hide_render, under a parent that can (static flags only)."""
    ok, todo = set(), [sc.collection]
    while todo:
        c = todo.pop()
        if c.hide_render:
            continue
        ok.add(c.name)
        todo.extend(c.children)
    return ok


def frames_on(o, sc, cache):
    if o.name in cache:
        return cache[o.name]
    if not any(c.name in cache["_colls"] for c in o.users_collection):
        cache[o.name] = None
        return None
    chain, x = [], o
    while x is not None:
        chain.append((x, hide_curve(x)))
        x = x.parent
    on = []
    for f in range(sc.frame_start, sc.frame_end + 1, 2):
        if not any((c.evaluate(f) > 0.5) if c is not None else x.hide_render for x, c in chain):
            on.append(f)
    cache[o.name] = (on[0], on[-1]) if on else None
    return cache[o.name]


RES = {t: {"sigs": set(), "names": set(), "texs": set(), "where": []} for t in MODELS}
for path in SCENES:
    bpy.ops.wm.open_mainfile(filepath=path)
    sc = bpy.context.scene
    cache = {"_colls": coll_renders(sc)}
    tex_objs = {}                          # packed size -> rendering objects whose material uses it
    for o in sc.objects:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if not (m and m.use_nodes and m.node_tree):
                continue
            for n in m.node_tree.nodes:
                im = getattr(n, "image", None)
                if im is not None and im.packed_file:
                    tex_objs.setdefault(im.packed_file.size, set()).add(o)
    for o in sc.objects:
        if o.type != "MESH" or o.data is None:
            continue
        sig = (len(o.data.vertices), len(o.data.polygons))
        nm = base(o.data.name)
        for t, M in MODELS.items():
            hit_s, hit_n = sig in M["sigs"], nm in M["names"]
            if not (hit_s or hit_n):
                continue
            fr = frames_on(o, sc, cache)
            if fr is None:
                continue
            if hit_s:
                RES[t]["sigs"].add(sig)
            if hit_n:
                RES[t]["names"].add(nm)
            RES[t]["where"].append((os.path.basename(path), o.name, fr))
    for size, objs in tex_objs.items():
        for t, M in MODELS.items():
            if size in M["texs"]:
                for o in objs:
                    fr = frames_on(o, sc, cache)
                    if fr is not None:
                        RES[t]["texs"].add(size)
                        RES[t]["where"].append((os.path.basename(path), o.name, fr))
                        break

report = {}
print("\nCREDITS CHECK  (models in", PROPS_DIR, "against", len(SCENES), "scene files)")
for t in sorted(MODELS, key=lambda s: [int(c) if c.isdigit() else c for c in re.split(r"(\d+)", s)]):
    M, R = MODELS[t], RES[t]
    frac = len(R["sigs"]) / len(M["sigs"]) if M["sigs"] else 0.0
    if R["texs"] or R["names"] or (M["sigs"] and frac >= 0.5):
        verdict = "IN FILM"
    elif R["sigs"]:
        verdict = "CHECK"
    else:
        verdict = "NOT IN"
    scenes = sorted({w[0] for w in R["where"]})
    spans = {}
    for sc_, _, (a, b) in R["where"]:
        lo, hi = spans.get(sc_, (a, b))
        spans[sc_] = (min(lo, a), max(hi, b))
    report[t] = {"verdict": verdict, "textures": len(R["texs"]), "mesh_names": sorted(R["names"])[:5],
                 "meshes_matched": f"{len(R['sigs'])}/{len(M['sigs'])}", "scenes": scenes,
                 "frames": {k: list(v) for k, v in spans.items()}}
    ev = f"textures {len(R['texs'])}/{len(M['texs'])}, names {len(R['names'])}, meshes {len(R['sigs'])}/{len(M['sigs'])}"
    where = "; ".join(f"{k} {v[0]}-{v[1]}" for k, v in sorted(spans.items())) or "-"
    print(f"  {t:6s} {verdict:8s} {ev:44s} {where}")
if OUT:
    json.dump(report, open(OUT, "w"), indent=1)
    print("wrote", OUT)
