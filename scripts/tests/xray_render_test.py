"""Render test of the x-ray fade on a casing with an inner liner: does the fade read as one see-through layer, or
does the liner flash over the skin? (Renders about 30 small frames: a minute or two.)

    nice -n 10 /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 \
        -P $ZD/scripts/tests/xray_render_test.py -- OUT_DIR [--samples 16] [--pct 25]

A closed hull (orange skin, light-grey liner on its inner faces: one mesh, two materials, like a lifeboat's canopy)
round a red block and a blue ball, on the void. fx.xray_fade takes it from alpha 1 to 0.25 over 8 frames, rendered
with the engine's settings (EEVEE, motion blur 0.5 from the frame's start), twice:
  new   as the engine builds it (Transparency Overlap off: one layer, the hull's nearest surface)
  old   the same with Transparency Overlap on (Blender's default, the engine before 2026-11-24)
Each is compared, frame by frame over the hull's pixels, with its reference: the hull's two held states (alpha 1 and
0.25, rendered with the same setting) mixed in linear light by the frame's shutter-mean alpha. A casing fading as one
layer is exactly a * skin + (1 - a) * behind, so a frame far from its mix is a flash (on the lifeboat film: the
liner's flat grey, then pink, for the fade's first frames).
PASS: every "new" fade frame within 0.035 of its mix (linear RMS), and "old" measurably off (the test sees the flash).
Writes OUT_DIR/new, OUT_DIR/old, OUT_DIR/held_*.png, OUT_DIR/xray_sheet.png (rows: old, new, new's mix) and
OUT_DIR/xray_render_test.json.
"""
import json
import os
import sys

import bmesh
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))            # scripts/ holds zdstyle
from zdstyle import fx, templates  # noqa: E402
from zdstyle.camera import CameraRig, own_fcurves  # noqa: E402
from zdstyle.look import hex_to_linear  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0] if argv and not argv[0].startswith("--") else "xray_render_test")
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith("--")}
SAMPLES, PCT = int(opt.get("samples", 16)), int(opt.get("pct", 25))
F_FADE, N_FADE, TO = 10, 8, 0.25
FRAMES = list(range(F_FADE - 1, F_FADE + N_FADE + 2))      # 9 .. 19: one before the fade, two after
os.makedirs(OUT, exist_ok=True)

scene = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
templates.setup(scene, preview=PCT / 100, era="2026", target=(0, 0, 1), floor=0.0)
scene.eevee.taa_render_samples = SAMPLES
scene.frame_start, scene.frame_end = FRAMES[0], FRAMES[-1]


def principled(name, hexcol, rough=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = hex_to_linear(hexcol)
    b.inputs["Roughness"].default_value = rough
    return m


# the hull: an ellipsoid shell, its inner faces (the liner) made by Solidify and drawn after the skin in the mesh
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0, location=(0, 0, 1.0))
hull = bpy.context.active_object
hull.name = "Hull"
hull.scale = (1.4, 0.62, 0.55)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
sol = hull.modifiers.new("shell", "SOLIDIFY")
sol.thickness, sol.offset = 0.04, -1.0
bpy.ops.object.modifier_apply(modifier="shell")
hull.data.materials.append(principled("HullSkin", "#E8622A"))
hull.data.materials.append(principled("HullLiner", "#DADADA", 0.7))
bm = bmesh.new()
bm.from_mesh(hull.data)
inner = 0
for fc in bm.faces:
    out = fc.calc_center_median()                       # object space: the hull is centred on its origin
    fc.material_index = 1 if fc.normal.dot(out) < 0 else 0
    inner += fc.material_index
bm.to_mesh(hull.data)
bm.free()
bpy.ops.mesh.primitive_cube_add(size=0.34, location=(-0.32, 0.0, 0.95))
bpy.context.active_object.data.materials.append(principled("Block", "#D0302A"))
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, location=(0.38, 0.0, 1.0))
bpy.context.active_object.data.materials.append(principled("Ball", "#2A5BD0"))
bpy.ops.object.shade_smooth()

rig = CameraRig("XR", target=(0, 0, 1.0), dist=3.6, az=18, el=10, lens=35, start=FRAMES[0])
rig.hold(len(FRAMES) + 1)
rig.finish()
scene.camera = rig.cam

fx.xray_fade([hull], F_FADE, frames=N_FADE, to_alpha=TO)
mats = [s.material for s in hull.material_slots]
alpha_socks = [next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Alpha"] for m in mats]
alpha_fcs = [fc for m, s in zip(mats, alpha_socks) for fc in own_fcurves(m.node_tree)
             if fc.data_path == s.path_from_id("default_value")]
assert len(alpha_fcs) == 2, f"expected the two hull materials' alpha keys, got {len(alpha_fcs)}"
overlap_new = [getattr(m, "use_transparency_overlap", None) for m in mats]


def render(path, frame):
    scene.frame_set(frame)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def held(path, value):
    """The hull with its alpha held at `value` (keys muted), a still: the scene doesn't move."""
    for fc in alpha_fcs:
        fc.mute = True
    for s in alpha_socks:
        s.default_value = value
    render(path, FRAMES[0])
    for fc in alpha_fcs:
        fc.mute = False


def load_linear(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]
    bpy.data.images.remove(img)
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def shutter_alpha(f):
    """The hull alpha averaged over frame f's shutter (motion blur 0.5 from the frame's start)."""
    sh = scene.render.motion_blur_shutter if scene.render.use_motion_blur else 0.0
    ts = [f + sh * (i + 0.5) / 32 for i in range(32)] if sh else [f]
    return float(np.mean([alpha_fcs[0].evaluate(t) for t in ts]))


results = {"overlap_engine": overlap_new, "inner_faces": inner, "frames": FRAMES, "cases": {}}
for case, overlap in (("new", False), ("old", True)):
    for m in mats:
        m.use_transparency_overlap = overlap
    os.makedirs(os.path.join(OUT, case), exist_ok=True)
    for f in FRAMES:
        render(os.path.join(OUT, case, f"f_{f:04d}.png"), f)
    held(os.path.join(OUT, f"held_{case}_1.png"), 1.0)
    held(os.path.join(OUT, f"held_{case}_{TO}.png"), TO)

sheet_rows = []
for case in ("old", "new"):
    h1 = load_linear(os.path.join(OUT, f"held_{case}_1.png"))
    h0 = load_linear(os.path.join(OUT, f"held_{case}_{TO}.png"))
    mask = np.abs(h1 - h0).max(axis=2) > 0.02                    # where the hull's alpha shows
    rows, errs, mixes = [], [], []
    for f in FRAMES:
        a = shutter_alpha(f)
        w = (a - TO) / (1.0 - TO)
        exp = w * h1 + (1 - w) * h0
        got = load_linear(os.path.join(OUT, case, f"f_{f:04d}.png"))
        err = float(np.sqrt(np.mean((got[mask] - exp[mask]) ** 2)))
        mean = got[mask].mean(axis=0)
        errs.append(err)
        rows.append(got)
        mixes.append(exp)
        results["cases"].setdefault(case, []).append(dict(frame=f, alpha=round(a, 4), rms_vs_mix=round(err, 4),
                                                          hull_mean_linear=[round(float(x), 4) for x in mean]))
    sheet_rows.append(rows)
    if case == "new":
        sheet_rows.append(mixes)
    results[f"{case}_max_rms"] = max(errs[1:-1])             # the fade frames (10 .. 18)

new_max, old_max = results["new_max_rms"], results["old_max_rms"]
ok = new_max < 0.035 and old_max > 2.0 * new_max and all(v is False for v in overlap_new)
results["ok"] = ok
for case in ("old", "new"):
    print(f"   {case}: " + "  ".join(f"f{r['frame']} a{r['alpha']:.2f} {r['rms_vs_mix']:.3f}"
                                    for r in results["cases"][case]), flush=True)
print(f"{'PASS' if ok else 'FAIL'} xray render    the engine's fade (overlap {overlap_new}) stays within "
      f"{new_max:.3f} of a one-layer fade on every frame; with overlap on it is off by up to {old_max:.3f} "
      f"(the liner over the skin); {inner} liner faces", flush=True)

# the sheet: rows old, new, new's one-layer mix; columns the frames (display sRGB)
h, w = sheet_rows[0][0].shape[:2]
big = np.zeros((h * len(sheet_rows), w * len(FRAMES), 3), dtype=np.float32)
for r, row in enumerate(sheet_rows):
    for c, im in enumerate(row):
        big[r * h:(r + 1) * h, c * w:(c + 1) * w] = im
srgb = np.where(big <= 0.0031308, big * 12.92, 1.055 * np.power(np.clip(big, 0, None), 1 / 2.4) - 0.055)
img = bpy.data.images.new("xray_sheet", width=big.shape[1], height=big.shape[0], alpha=False)
img.pixels[:] = np.concatenate([np.clip(srgb, 0, 1)[::-1], np.ones(big.shape[:2] + (1,), np.float32)],
                               axis=2).ravel()
img.filepath_raw = os.path.join(OUT, "xray_sheet.png")
img.file_format = "PNG"
img.save()
json.dump(results, open(os.path.join(OUT, "xray_render_test.json"), "w"), indent=1)
print("sheet", os.path.join(OUT, "xray_sheet.png"), flush=True)
print("ALL PASS" if ok else "SOME FAILED", flush=True)
if not ok:
    sys.exit(1)
