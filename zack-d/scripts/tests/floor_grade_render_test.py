"""Render test of the void floor: does it show the void's own colour everywhere but in shadow, and does it stay so when
the key light turns danger_red? Renders small EEVEE stills (about a minute), an eye-level camera on a 1.8 m figure with
the floor running to its far edge behind it.

    nice -n 10 /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 \\
        -P $ZD/scripts/tests/floor_grade_render_test.py -- OUT_DIR [--samples 16] [--pct 25]

A. The engine's own rig (templates.setup: the studio lights, a void floor, look.floor_rig):
     void        the floor hidden: the void alone, what the floor must look like where nothing shadows it
     bare_old    no figure, the floor as the engine made it before 2026-11-25 (every light on it, divided by
                 lit_level 0.9, the flat backdrop colour): a band under the horizon about 37 % darker than the void
     bare        no figure, the engine's floor
     old         the figure on the old floor (its shadow, to compare depths)
     normal      the figure on the engine's floor
     danger      the studio key danger_red (+ look.floor_follow_key, as build.py does): it no longer lights the floor
B. A scene with a sun of its own as the key, lighting the floor (the wing-fuel film's way: look.lights false):
     b_normal    the white key
     b_red_luma  the key danger_red, the floor still reading luminance (the engine before 2026-11-24: A04's band)
     b_red       the key danger_red, the floor's weights keyed by look.floor_follow_key

Checks, over the picture less the figure's box (padded), in 8-bit sRGB levels unless said:
  seamless floor    bare vs void: the worst row within 1.5 levels, 99 % of pixels within 3
  test sees band    bare_old vs void: the worst row at least 8 levels off
  shadow kept       normal's shadow at least 6 levels deep, and as deep as the old floor's shadow on its own floor
                    within 0.7-1.4x (linear, darkest 1 %; config.LOOK["floor_shadow"] is set to keep it so)
  void round it     normal vs void, outside the shadow: the worst row within 1.5 levels
  danger, the rig   danger vs normal: mean within 0.002 (linear); floor_follow_key leaves the rig's floors alone
  danger, own sun   b_red within 0.01 of b_normal (mean, linear), b_red_luma at least 3x further off
Writes OUT_DIR/*.png, floor_sheet.png (row A, row B) and floor_grade_render_test.json.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from zdstyle import config, look, templates  # noqa: E402
from zdstyle.camera import CameraRig  # noqa: E402
from zdstyle.look import hex_to_linear  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0] if argv and not argv[0].startswith("--") else "floor_grade_render_test")
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith("--")}
SAMPLES, PCT = int(opt.get("samples", 16)), int(opt.get("pct", 25))
os.makedirs(OUT, exist_ok=True)
scene = bpy.context.scene
RED = hex_to_linear(config.PALETTE["danger_red"])[:3]


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)


def figure():
    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=1.8, location=(0, 0, 0.9))
    fig = bpy.context.active_object
    fig.name = "Figure"
    m = bpy.data.materials.new("FigureMat")
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = \
        hex_to_linear("#C9C2B8")
    fig.data.materials.append(m)
    return fig


def camera():
    rig = CameraRig("FG", target=(0, 0, 1.2), dist=4.5, az=-15, el=2, lens=35, start=1)
    rig.hold(2)
    rig.finish()
    scene.camera = rig.cam
    scene.frame_set(1)
    return rig.cam


def settings():
    scene.eevee.taa_render_samples = SAMPLES
    scene.render.use_motion_blur = False            # stills of one frame: nothing moves


def render(name):
    """(sRGB 0-255 float array, linear array) of a still, top row first."""
    scene.render.filepath = os.path.join(OUT, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(scene.render.filepath, check_existing=False)
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]
    bpy.data.images.remove(img)
    return a * 255.0, np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def off_figure(fig, cam, h, w):
    """True outside the figure's box on screen, padded (the figure itself changes on purpose)."""
    cs = [world_to_camera_view(scene, cam, fig.matrix_world @ Vector(c)) for c in fig.bound_box]
    x0, x1 = min(c.x for c in cs), max(c.x for c in cs)
    y0, y1 = min(c.y for c in cs), max(c.y for c in cs)
    px, py = 0.15 * (x1 - x0), 0.05 * (y1 - y0)
    m = np.ones((h, w), bool)
    m[max(0, int((1 - y1 - py) * h)):min(h, int((1 - y0 + py) * h) + 1),
      max(0, int((x0 - px) * w)):min(w, int((x1 + px) * w) + 1)] = False
    return m


def row_worst(a, b, mask):
    """The worst row's mean |a - b| (sRGB levels, channels averaged) over the masked pixels, and its row."""
    d = np.abs(a - b).mean(axis=2)
    cnt = mask.sum(axis=1)
    rows = np.where(cnt > 0, (d * mask).sum(axis=1) / np.maximum(cnt, 1), 0.0)
    k = int(np.argmax(rows))
    return float(rows[k]), k


res = {"samples": SAMPLES, "pct": PCT}
checks = []
lumas = np.array(look.LUMA)

# ---------------------------------------------------------------- A: the engine's rig
clear()
templates.setup(scene, preview=PCT / 100, era="2026", target=(0, 0, 1.0), floor=0.0)
settings()
fig = figure()
cam = camera()
new_floor = bpy.data.objects["ZD_VoidFloor"]
fsun = bpy.data.objects.get(look.FLOOR_SUN)
# the floor before 2026-11-25: every light on it, lit_level 0.9, the flat colour (made after the rig, so not in it)
old_floor = look.void_floor(scene, z=0.0, name="OldFloor", backdrop=config.LOOK["void_2026"]["horizon"])
res["floor_sun"] = dict(energy=round(fsun.data.energy, 4), angle_deg=round(math.degrees(fsun.data.angle), 1)) \
    if fsun else None
res["open_read"] = round(new_floor.material_slots[0].material["zd_floor_open_read"], 4)


def show(*obs):
    for ob in (fig, new_floor, old_floor):
        ob.hide_render = ob not in obs


S = {}
show()
S["void"] = render("void")
show(old_floor)
S["bare_old"] = render("bare_old")
show(new_floor)
S["bare"] = render("bare")
show(old_floor, fig)
S["old"] = render("old")
show(new_floor, fig)
S["normal"] = render("normal")
bpy.data.objects.remove(old_floor, do_unlink=True)
key = bpy.data.objects["ZD_Key"]
white = tuple(key.data.color)
key.data.color = RED
followed = look.floor_follow_key(scene, key, 1, white)
S["danger"] = render("danger")
key.data.color = white
h, w = S["void"][0].shape[:2]
mask = off_figure(fig, cam, h, w)

worst, wr = row_worst(S["bare"][0], S["void"][0], mask)
p99 = float(np.percentile(np.abs(S["bare"][0] - S["void"][0]).max(axis=2)[mask], 99))
checks.append(("seamless floor", worst <= 1.5 and p99 <= 3.0,
               f"the engine's bare floor vs the void: worst row {wr} off by {worst:.2f} levels, 99 % of pixels "
               f"within {p99:.1f}"))
worst_o, wro = row_worst(S["bare_old"][0], S["void"][0], mask)
checks.append(("test sees band", worst_o >= 8.0,
               f"the old floor vs the void: worst row {wro} off by {worst_o:.1f} levels (the band)"))
res["bare"] = dict(worst_row=wr, worst_levels=round(worst, 3), p99=round(p99, 2))
res["bare_old"] = dict(worst_row=wro, worst_levels=round(worst_o, 2))


def shadow(lit, bare):
    """(mask of the shadow off the figure, its depth: 1 - the darkest 1 % of lit / bare in linear light)."""
    sh = mask & ((bare[0] - lit[0]).mean(axis=2) > 3.0)
    if not sh.any():
        return sh, 0.0, 0.0
    ratio = (lit[1] @ lumas) / np.maximum(bare[1] @ lumas, 1e-6)
    levels = float(np.percentile((bare[0] - lit[0]).mean(axis=2)[sh], 99))
    return sh, 1.0 - float(np.percentile(ratio[sh], 1)), levels


sh_new, depth_new, lv_new = shadow(S["normal"], S["bare"])
sh_old, depth_old, lv_old = shadow(S["old"], S["bare_old"])
rel = depth_new / depth_old if depth_old > 0 else 0.0
checks.append(("shadow kept", lv_new >= 6.0 and 0.7 <= rel <= 1.4,
               f"the figure's shadow on the engine's floor: {int(sh_new.sum())} px, {lv_new:.0f} levels deep, depth "
               f"{depth_new:.2f} (the old floor's on its own floor: {depth_old:.2f}, {lv_old:.0f} levels; x{rel:.2f})"))
round_it = mask & ~sh_new & ~sh_old
worst_n, wrn = row_worst(S["normal"][0], S["void"][0], round_it)
checks.append(("void round it", worst_n <= 1.5,
               f"the engine's floor with the figure, outside its shadow, vs the void: worst row {wrn} off by "
               f"{worst_n:.2f} levels"))
dd = float(np.abs(S["danger"][1] - S["normal"][1]).mean(axis=2)[mask].mean())
checks.append(("danger, the rig", dd <= 0.002 and followed is None,
               f"the studio key danger_red: the floor {dd:.5f} off normal (linear mean); floor_follow_key "
               f"{'left the floors alone' if followed is None else 'keyed weights ' + str(followed)}"))
res.update(shadow_new=dict(px=int(sh_new.sum()), depth=round(depth_new, 3), levels=round(lv_new, 1)),
           shadow_old=dict(px=int(sh_old.sum()), depth=round(depth_old, 3), levels=round(lv_old, 1)),
           round_it=dict(worst_row=wrn, worst_levels=round(worst_n, 3)), danger_rig=round(dd, 6))

# ---------------------------------------------------------------- B: the scene's own sun as the key
clear()
templates.setup(scene, preview=PCT / 100, era="2026", target=(0, 0, 1.0), lights=False, floor=0.0, rig_floor=False)
settings()
sd = bpy.data.lights.new("ZD_Key", "SUN")
sd.energy, sd.angle = 3.2, math.radians(5.0)
sd.color = hex_to_linear("#FFF4EA")[:3]
if hasattr(sd, "use_shadow_jitter"):
    sd.use_shadow_jitter = True
skey = bpy.data.objects.new("ZD_Key", sd)
scene.collection.objects.link(skey)
skey.rotation_euler = (math.radians(42), math.radians(8), math.radians(-35))
fig_b = figure()
cam_b = camera()
look.floor_rig(scene)
res["b_floor_sun"] = bpy.data.objects.get(look.FLOOR_SUN) is not None
b_white = tuple(skey.data.color)
S["b_normal"] = render("b_normal")
mat_b = bpy.data.objects["ZD_VoidFloor"].material_slots[0].material
sock_b = look.floor_weights_socket(mat_b)
skey.data.color = RED
sock_b.default_value = look.LUMA
S["b_red_luma"] = render("b_red_luma")
v = look.floor_follow_key(scene, skey, 1, b_white)
S["b_red"] = render("b_red")
mask_b = off_figure(fig_b, cam_b, h, w)
e_red = float(np.abs(S["b_red"][1] - S["b_normal"][1]).mean(axis=2)[mask_b].mean())
e_luma = float(np.abs(S["b_red_luma"][1] - S["b_normal"][1]).mean(axis=2)[mask_b].mean())
checks.append(("danger, own sun", e_red < 0.01 and e_luma > 3 * e_red and not res["b_floor_sun"],
               f"a sun key danger_red: the floor following it {e_red:.4f} off normal, read as luminance {e_luma:.4f} "
               f"(weights {[round(x, 4) for x in v] if v else None}; no floor sun added: {not res['b_floor_sun']})"))
res.update(b=dict(red=round(e_red, 5), red_luma=round(e_luma, 5), weights=[round(x, 4) for x in v] if v else None))

# ---------------------------------------------------------------- the sheet: row A, row B
row_a = np.concatenate([S[k][1] for k in ("void", "bare_old", "bare", "old", "normal", "danger")], axis=1)
row_b = np.concatenate([S[k][1] for k in ("b_normal", "b_red_luma", "b_red")] + [np.ones_like(S["void"][1])] * 3,
                       axis=1)
big = np.concatenate([row_a, row_b], axis=0)
srgb = np.where(big <= 0.0031308, big * 12.92, 1.055 * np.power(np.clip(big, 0, None), 1 / 2.4) - 0.055)
img = bpy.data.images.new("floor_sheet", width=big.shape[1], height=big.shape[0], alpha=False)
img.pixels[:] = np.concatenate([np.clip(srgb, 0, 1)[::-1], np.ones(big.shape[:2] + (1,), np.float32)], axis=2).ravel()
img.filepath_raw = os.path.join(OUT, "floor_sheet.png")
img.file_format = "PNG"
img.save()

ok = all(c[1] for c in checks)
res["checks"] = [dict(name=n, ok=o, info=i) for n, o, i in checks]
res["ok"] = ok
json.dump(res, open(os.path.join(OUT, "floor_grade_render_test.json"), "w"), indent=1)
print(f"   floor sun {res['floor_sun']}, open read {res['open_read']}", flush=True)
for name, o, info in checks:
    print(f"{'PASS' if o else 'FAIL'} {name:16s} {info}", flush=True)
print("sheet", os.path.join(OUT, "floor_sheet.png"), flush=True)
print("ALL PASS" if ok else "SOME FAILED", flush=True)
if not ok:
    sys.exit(1)
