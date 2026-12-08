"""Engine-in-Blender motion test (no render): do the cameras the engine builds move the image
the way the measured reference shots do?

    nice -n 19 /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
        --python-exit-code 1 -P $ZD/scripts/tests/blender_motion_test.py [-- --save OUT.blend --json OUT.json]

For every frame, a 9x9 grid of points on the subject plane is projected through the engine's
camera (world_to_camera_view) to a 360x640 image, and a similarity transform is fitted
between consecutive frames, the same quantity analyze_video.py measures with optical flow on
the real Shorts. Per-frame curves are then compared with tests/data/curves/*.json.
Also builds a whip chain, the effects and the look once, to catch API errors, and then build.py's guards:
plan options, beats that overrun their shot, markers on the plan, pulse fades, the x-ray's one layer, the cue check,
and (since the wing-fuel film, 2026-11-24) whip room, the frame plan, pulses inside their shot, the floor under the
danger grade and xray_mix.py's fade list, (2026-11-25) the void floors' own light (look.floor_rig), (2026-11-27,
the Padma film) the crash-in's landing, read back from the keyed cameras, (2026-11-28, the hyperloop film) the
whip end margin and arrows that cast no shadow, and (2026-11-29) cam_clearance.py looking at each cut frame where
its shutter closes and (2026-11-29, the Mumbai film) the filler drift going the way each shot's last move went: 27
checks.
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
sys.path.insert(0, os.path.dirname(HERE))            # scripts/ holds zdstyle
CURVES = os.path.join(HERE, "data", "curves")
from zdstyle import config, fx, look, templates  # noqa: E402
from zdstyle.camera import CameraRig  # noqa: E402

W, H = 360, 640
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SAVE = argv[argv.index("--save") + 1] if "--save" in argv else None
JSON_OUT = argv[argv.index("--json") + 1] if "--json" in argv else None

scene = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
scene.render.resolution_x, scene.render.resolution_y = 1080, 1920


def plane_points(rig, size=0.4):
    """Grid on the plane through the target, perpendicular to the first view direction."""
    s = rig.log[0][1]
    pos, rot = CameraRig.pose(s)
    fwd = (s["target"] - pos).normalized()
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(fwd).normalized()
    pts = []
    for i in np.linspace(-1, 1, 9):
        for j in np.linspace(-1, 1, 9):
            pts.append(s["target"] + right * (i * size) + up * (j * size * 16 / 9))
    return pts


def fit_similarity(p, q):
    """Least-squares q = s R p + t; returns (ln s, tx_centre, ty_centre) in pixels."""
    pc, qc = p.mean(0), q.mean(0)
    P, Q = p - pc, q - qc
    a = (P * Q).sum() / (P * P).sum()
    b = (P[:, 0] * Q[:, 1] - P[:, 1] * Q[:, 0]).sum() / (P * P).sum()
    A = np.array([[a, -b], [b, a]])
    t = qc - A @ pc
    c = np.array([W / 2, H / 2])
    tc = A @ c + t - c
    return math.log(math.hypot(a, b)), tc[0], tc[1]


def image_curve(rig):
    pts = plane_points(rig)
    frames = [f for f, _ in rig.log]
    proj = []
    for f in frames:
        scene.frame_set(f)
        scene.camera = rig.cam
        xy = []
        for p in pts:
            v = world_to_camera_view(scene, rig.cam, p)
            xy.append((v.x * W, (1 - v.y) * H))
        proj.append(np.array(xy))
    out = [fit_similarity(proj[i - 1], proj[i]) for i in range(1, len(proj))]
    return np.array(out)


def compare(name, eng, ref_file, comp):
    m = json.load(open(os.path.join(CURVES, ref_file)))
    meas = np.array(m["per_frame"])
    col = {"zoom": 0, "x": 1, "y": 2}[comp]
    e = eng[:, col] / (W if comp in ("x", "y") else 1)
    n = min(len(e), len(meas))
    e, meas = e[:n], meas[:n]
    rel = float(np.sqrt(np.mean((e - meas) ** 2)) / max(np.mean(np.abs(meas)), 1e-9))
    ce, cm = np.cumsum(e), np.cumsum(meas)
    prog = float(np.sqrt(np.mean((ce / ce[-1] - cm / cm[-1]) ** 2)))
    tot = float(abs(ce[-1] - cm[-1]) / abs(cm[-1]))
    ok = prog < 0.03 and tot < 0.05
    print(f"{'PASS' if ok else 'FAIL'} {name:14s} frames {n:4d}  progress RMSE {prog:.4f}  total {ce[-1]:+.4f} vs {cm[-1]:+.4f} "
          f"({tot:.2%})  per-frame RMSE {rel:.1%} of mean speed")
    return dict(case=name, frames=n, progress_rmse=round(prog, 4), total_engine=round(float(ce[-1]), 4),
                total_measured=round(float(cm[-1]), 4), total_err=round(tot, 4), per_frame_rel_rmse=round(rel, 4),
                ok=ok, engine_per_frame=[round(float(x), 5) for x in e])


results = []
P = config.PRESETS
# T1: crash-in opener (9/11 Short f2-24), with the settle drift after it as plans build it (its 18 frames compared)
r1 = CameraRig("T1", target=(0, 0, 1.6), dist=2.0 * P["crash_in"]["scale"], el=5, lens=24, start=1)
r1.crash_in()
r1.drift(10)
results.append(compare("T1 crash_in", image_curve(r1.finish()), "A_crashzoom_9vh_2_24.json", "zoom"))
# T2: the whole Stitches take (5 beats, 929 frames)
r2 = templates.macro_one_take("T2", target=(10, 0, 1), dist=0.9, start=1)
eng2 = image_curve(r2)
results.append(compare("T2 stitches b1", eng2[0:125], "E_stitches_b1.json", "zoom"))
results.append(compare("T2 stitches b3", eng2[215:660], "E_stitches_b3.json", "zoom"))
results.append(compare("T2 stitches b5", eng2[712:929], "E_stitches_b5.json", "zoom"))
# whole-take cumulative magnification against the measured take, sampled each second
m_full = np.cumsum(json.load(open(os.path.join(CURVES, "E_stitches_full.json")))["per_frame"])
e_full = np.cumsum(eng2[:, 0])
n = min(len(m_full), len(e_full))
secs = list(range(0, n, 30))
diff = [abs(math.exp(e_full[i]) / math.exp(m_full[i]) - 1) for i in secs]
ok = max(diff) < 0.15
print(f"{'PASS' if ok else 'FAIL'} T2 whole take   magnification within {max(diff):.1%} of measured at every second "
      f"(engine x{math.exp(e_full[n-1]):.3f}, measured x{math.exp(m_full[n-1]):.3f})")
results.append(dict(case="T2 whole take", max_mag_err=round(max(diff), 4), ok=ok,
                    engine_mag=[round(math.exp(e_full[i]), 4) for i in secs], measured_mag=[round(math.exp(m_full[i]), 4) for i in secs]))
# T3: whip departure (9/11 f476-487)
r3 = CameraRig("T3", target=(20, 0, 1), dist=3.0, lens=24, start=1)
r3.whip_depart("push")
results.append(compare("T3 whip_depart", image_curve(r3.finish()), "B_whip_depart_push.json", "zoom"))
# T4: tilt settle (9/11 f454-474), content moves up 0.47 frame widths
r4 = CameraRig("T4", target=(30, 0, 1), dist=4.0, lens=24, start=1)
r4.tilt(-P["tilt_settle"]["fw"], P["tilt_settle"]["frames"], P["tilt_settle"]["ease"])
results.append(compare("T4 tilt_settle", image_curve(r4.finish()), "B_tilt_arrive.json", "y"))

# structural: whip chain + markers, look, effects
shots = [dict(name="C1", target=(0, 0, 1), dist=3, frames=60, move="crash_in"),
         dict(name="C2", target=(5, 0, 1), dist=2, frames=50, transition_in="whip", move="pull", whip_kind="push"),
         dict(name="C3", target=(9, 0, 1), dist=2, frames=45, transition_in="cut", move="pan"),
         dict(name="C4", target=(12, 0, 1), dist=2, frames=40, transition_in="whip", move="orbit", whip_kind="orbit")]
rigs = templates.whip_chain(shots)
templates.bind_markers(rigs)
templates.setup(preview=0.5, era="2026", floor=0.0)
bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 0, 1))
cube = bpy.context.active_object
fx.highlight_pulse(cube, 30)
bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=1.0, location=(5, 0, 1))
fx.xray_fade([bpy.context.active_object], 70)
bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=2.0, location=(9, 0, 1), rotation=(0, math.pi / 2, 0))
fx.glow_travel(bpy.context.active_object, 120, 150, axis="Z")
fx.arrow((12, -0.2, 1), (12, 0.3, 1), 170)
chain_ok = [m.camera.name for m in scene.timeline_markers] == [r.cam.name for r in rigs] and \
    scene.frame_end == rigs[-1].end and all(r.end > r.start for r in rigs)
print(f"{'PASS' if chain_ok else 'FAIL'} structure       whip chain {[(r.name, r.start, r.end) for r in rigs]}, markers bound, "
      f"look + 4 effects built")
results.append(dict(case="structure", ok=chain_ok, rigs=[(r.name, r.start, r.end) for r in rigs]))

# --- fixes from the first test run (2026-11-22): pan direction, held x-rays, arrows that go, pulse colours,
#     build.py's whip direction / danger grade / continue / rebuild guard
import importlib.util  # noqa: E402
from zdstyle.camera import own_fcurves  # noqa: E402


def proj_x(cam, p, f):
    scene.frame_set(f)
    return world_to_camera_view(scene, cam, Vector(p)).x


def fc_at(idb, path, f, index=0):
    return next(fc for fc in own_fcurves(idb) if fc.data_path == path and fc.array_index == index).evaluate(f)


rp = CameraRig("PAN", target=(30, 0, 1), dist=2.0, lens=35, start=400)
rp.pan(0.3, 30)
rp.finish()
dx = proj_x(rp.cam, (30, 0, 1), 430) - proj_x(rp.cam, (30, 0, 1), 400)
rd = CameraRig("WD", target=(34, 0, 1), dist=2.0, lens=35, start=440)
rd.whip_depart("pan", 1.2, 11)
rd.finish()
ra = CameraRig("WA", target=(38, 0, 1), dist=2.0, lens=35, start=452)
ra.whip_arrive("pan", 1.2, 11)
ra.finish()
d_dep = proj_x(rd.cam, (34, 0, 1), 451) - proj_x(rd.cam, (34, 0, 1), 440)
d_arr = proj_x(ra.cam, (38, 0, 1), 463) - proj_x(ra.cam, (38, 0, 1), 452)
ok = abs(dx + 0.3) < 0.02 and d_dep < -0.5 and d_arr < -0.5
print(f"{'PASS' if ok else 'FAIL'} pan direction   pan(+0.3) moves the subject {dx:+.3f} frame widths (want -0.30: "
      f"content left); whip pan depart {d_dep:+.2f}, arrive {d_arr:+.2f} (both content left)")
results.append(dict(case="pan_direction", ok=ok, dx=dx, depart=d_dep, arrive=d_arr))

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, location=(40, 0, 1))
skin = bpy.context.active_object
mat = bpy.data.materials.new("skin")
mat.use_nodes = True
skin.data.materials.append(mat)
fx.xray_fade([skin], 500)                               # out over 8 frames
fx.xray_fade([skin], 560, frames=0, to_alpha=1.0)       # back on at once (a cut)
fx.xray_fade([skin], 600, to_alpha=0.2)                 # glassy
bs = next(n for n in skin.material_slots[0].material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
al = {f: round(fx._value_at(bs.inputs["Alpha"], f), 3) for f in (499, 508, 530, 559, 560, 580, 608, 650)}
want = {499: 1.0, 508: 0.0, 530: 0.0, 559: 0.0, 560: 1.0, 580: 1.0, 608: 0.2, 650: 0.2}
ok = all(abs(al[f] - v) < 0.01 for f, v in want.items())
print(f"{'PASS' if ok else 'FAIL'} xray holds      alpha by frame {al} (want {want})")
results.append(dict(case="xray_hold", ok=ok, alpha=al))

ar = fx.arrow((44, -0.05, 1), (44, 0.05, 1), 700, until=720)
scl = {f: round(fc_at(ar, "scale", f), 4) for f in (699, 703, 715, 720, 721)}
half_w = max(abs(v.co.x) for v in ar.data.vertices)
bpy.ops.mesh.primitive_cube_add(size=0.1, location=(46, 0, 1))
pc = bpy.context.active_object
fx.highlight_pulse(pc, 740)
fx.highlight_pulse(pc, 760)
fx.highlight_pulse(pc, 780, "danger_red")
mixes = sorted(n.name for n in pc.material_slots[0].material.node_tree.nodes if n.name.startswith("zd_pulse_"))
ok = scl[699] < 1e-3 and abs(scl[703] - 1) < 0.01 and abs(scl[715] - 1) < 0.01 and abs(scl[720] - 1) < 0.01 \
    and scl[721] < 1e-3 and abs(half_w - 0.0105) < 0.0015 and len([m for m in mixes if m.endswith("_mix")]) == 2 \
    and not ar.visible_shadow
print(f"{'PASS' if ok else 'FAIL'} arrow + pulses  arrow scale by frame {scl} (gone after 720), head half-width "
      f"{half_w * 1000:.1f} mm on a 10 cm arrow, casts a shadow: {ar.visible_shadow} (want False: the hyperloop film's "
      f"arrows threw arrow shapes on the floor); pulse mix nodes {[m for m in mixes if m.endswith('_mix')]}")
results.append(dict(case="arrow_pulse", ok=ok, scale=scl, half_width=half_w, mixes=mixes, shadow=ar.visible_shadow))

spec = importlib.util.spec_from_file_location("zd_build", os.path.join(os.path.dirname(HERE), "build.py"))
zb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zb)
plan = dict(look=dict(era="2026"), start=800, shots=[
    dict(name="B1", frames=30, target=[50, 0, 1], dist=2, lens=35, transition_in="start", move="push"),
    dict(name="B2", frames=30, target=[54, 0, 1], dist=2, lens=35, transition_in="whip", whip_kind="pan",
         whip_dir="left", move="push", grade="danger"),
    dict(name="B3", frames=20, transition_in="jumpcut", target=[0, 0, 0], dist=1, lens=24, move="push",
         **{"continue": True})])
b1, b2, b3 = zb.build(plan)
dep = proj_x(b1.cam, (50, 0, 1), b1.end) - proj_x(b1.cam, (50, 0, 1), b1.end - 10)
arr = proj_x(b2.cam, (54, 0, 1), b2.start + 10) - proj_x(b2.cam, (54, 0, 1), b2.start)
key = bpy.data.objects["ZD_Key"]
red = [round(fc_at(key.data, "color", f, 1), 3) for f in (b1.start, b2.start, b3.start)]   # green channel
scene.frame_set(b2.end)
p2, l2 = b2.cam.matrix_world.translation.copy(), b2.cam.data.lens
scene.frame_set(b3.start)
p3, l3 = b3.cam.matrix_world.translation.copy(), b3.cam.data.lens
try:
    zb.build(plan)
    guard = False
except SystemExit as e:
    guard = "already holds a build" in str(e)
ok = dep > 0.5 and arr > 0.5 and red[1] < 0.2 < red[0] and abs(red[2] - red[0]) < 1e-3 \
    and (p3 - p2).length < 0.05 and abs(l3 - l2) < 1e-6 and guard
print(f"{'PASS' if ok else 'FAIL'} build options   whip_dir left: depart {dep:+.2f}, arrive {arr:+.2f} (content "
      f"right); key light green {red} (danger dips it); continue: B3 starts {(p3 - p2).length * 1000:.1f} mm from "
      f"B2's end, lens {l2:.1f}->{l3:.1f}; rebuild refused: {guard}")
results.append(dict(case="build_options", ok=ok, depart=dep, arrive=arr, key_green=red, guard=guard))

# --- beats longer than their shot (the lifeboat film, 2026-11-22: one montage shot ran 4 frames long and every
#     later cut was 5 frames late): refused before anything is keyed; a plan that fits lands every marker on its start
if "zd_built" in scene:                 # build_options built into this scene; these two cases build again
    del scene["zd_built"]
over = dict(look=dict(era="2026"), start=900, shots=[
    dict(name="OV1", frames=30, target=[60, 0, 1], dist=2, lens=35, transition_in="start", move="push"),
    dict(name="OV2", frames=36, target=[62, 0, 1], dist=2, lens=35, transition_in="whip", whip_kind="pan",
         beats=[["push", 1.3, 10], ["hold", 4]]),             # 14 frames; it has 36 - 1 - 11 - 11 = 13
    dict(name="OV3", frames=23, target=[64, 0, 1], dist=2, lens=35, transition_in="whip"),   # push 1, has 0
    dict(name="OV4", frames=30, target=[66, 0, 1], dist=2, lens=35, transition_in="whip",
         beats=[["orbit", 10, 12]])])
before = (len(bpy.data.objects), len(scene.timeline_markers), len(bpy.data.actions))
try:
    zb.build(over)
    msg = ""
except SystemExit as e:
    msg = str(e)
untouched = (len(bpy.data.objects), len(scene.timeline_markers), len(bpy.data.actions)) == before \
    and "zd_built" not in scene
ok = "OV2's beats need 14 frames, it has 13" in msg and "OV3's push move (no beats) needs 1 frame, it has 0" in msg \
    and "OV1" not in msg and "OV4" not in msg and untouched
print(f"{'PASS' if ok else 'FAIL'} beats overrun   refused before keying anything ({untouched}): {msg[:150]}...")
results.append(dict(case="beats_overrun", ok=ok, message=msg, untouched=untouched))

fit = dict(look=dict(era="2026"), start=1000, shots=[
    dict(name="FT1", frames=30, target=[70, 0, 1], dist=2, lens=35, transition_in="start",
         beats=[["crash_in"]],                                # 18 = 30 - 1 - 11 (whip out), to the frame
         fx=[["arrow", [69.95, 0, 1.05], [70.05, 0, 1.05], 2]]),               # in the picture: no warning
    dict(name="FT2", frames=36, target=[72, 0, 1], dist=2, lens=35, transition_in="whip", whip_kind="pan",
         beats=[["push", 1.3, 9], ["hold", 4]],               # 13 = 36 - 1 - 11 - 11
         fx=[["arrow", [90, 0, 1], [91, 0, 1], 12]]),         # 18 m off to the side: the cue check flags it
    dict(name="FT3", frames=24, target=[74, 0, 1], dist=2, lens=35, transition_in="whip"),   # push 1 = 24 - 1 - 22
    dict(name="FT4", frames=25, target=[76, 0, 1], dist=2, lens=35, transition_in="whip",
         beats=[["orbit", 10, 6]]),                           # 6 of 13: the rest drifts
    dict(name="FT5", frames=20, target=[78, 0, 1], dist=2, lens=35, transition_in="cut", move="pan",
         direction="left"),
    dict(name="FT6", frames=12, transition_in="jumpcut", target=[0, 0, 0], dist=1, lens=24, beats=[["hold", 11]],
         **{"continue": True})])
try:
    rigs_f, err = zb.build(fit), ""
except SystemExit as e:
    rigs_f, err = [], str(e)
want, f = [], fit["start"]
for sh in fit["shots"]:
    want.append(f)
    f += sh["frames"]
marks = {}
for m in scene.timeline_markers:
    if m.camera is not None:
        marks.setdefault(m.camera.name, []).append(m.frame)
got = [marks.get(r.cam.name) for r in rigs_f]
lengths_ok = len(rigs_f) == len(want) and all(r.end - r.start + 1 == sh["frames"] for r, sh in zip(rigs_f, fit["shots"]))
caught = ""
if rigs_f:                               # the check itself: a marker moved off its start is refused, by name
    mk = next(m for m in scene.timeline_markers if m.camera == rigs_f[3].cam)
    mk.frame += 1
    try:
        zb.check_markers(fit, rigs_f, scene)
    except SystemExit as e:
        caught = str(e)
    mk.frame -= 1
cue_w = json.loads(scene.get("zd_cue_warnings", "[]"))
cue_ok = len(cue_w) == 1 and cue_w[0].startswith("FT2 arrow 1") and "never shows" in cue_w[0]
ok = not err and got == [[s] for s in want] and lengths_ok and "FT4 marker on 1091, plan start 1090" in caught \
    and all(n not in caught for n in ("FT1", "FT2", "FT3", "FT5", "FT6")) and cue_ok
print(f"{'PASS' if ok else 'FAIL'} markers on plan markers {[g[0] if g else None for g in got]} vs plan starts {want}, "
      f"each shot its planned length: {lengths_ok}; a marker moved a frame is refused: {bool(caught)} {err}; "
      f"build's cue check flags only FT2's off-picture arrow: {cue_ok} {cue_w if not cue_ok else ''}")
results.append(dict(case="markers_on_plan", ok=ok, markers=got, want=want, error=err, caught=caught))

# --- the lifeboat film's final render (2026-11-24): flashes that snapped off, an x-ray that flashed its liner, cues
#     outside the picture or hidden
from zdstyle import cues  # noqa: E402

bpy.ops.mesh.primitive_cube_add(size=0.1, location=(48, 0, 1))
pf_ob = bpy.context.active_object
fx.highlight_pulse(pf_ob, 1100)
mix = next(n for n in pf_ob.material_slots[0].material.node_tree.nodes if n.name.endswith("_mix"))
fall = [round(fx._value_at(mix.inputs["Fac"], f), 3) for f in range(1103, 1108)]
want_fall = [0.85, 0.255, 0.102, 0.034, 0.0]                       # hold, then 0.30 / 0.12 / 0.04 of the peak, 0
ok = all(abs(a - b) < 0.002 for a, b in zip(fall, want_fall))
print(f"{'PASS' if ok else 'FAIL'} pulse fade      fall {fall} (want {want_fall}: each frame visibly dimmer, not a "
      f"linear fall that stays saturated at emission 4 and vanishes in one frame)")
results.append(dict(case="pulse_fade", ok=ok, fall=fall))

ovl = [getattr(s.material, "use_transparency_overlap", False) for s in skin.material_slots]
method = [getattr(s.material, "surface_render_method", "BLENDED") for s in skin.material_slots]
ok = not any(ovl) and all(m == "BLENDED" for m in method)
print(f"{'PASS' if ok else 'FAIL'} xray one layer  render method {method}, transparency overlap {ovl} (want off: with it "
      f"on, a casing's inner liner draws over its skin the moment alpha leaves 1; xray_render_test.py renders it)")
results.append(dict(case="xray_one_layer", ok=ok, overlap=ovl, method=method))

# the cue check: a scene where it must find an arrow off the picture, a part behind a wall and a part the render
# hides, and must not flag an arrow in the picture or a part seen through an x-rayed casing
rc = CameraRig("CUE", target=(300, 0, 1), dist=4.0, lens=35, start=1200)
rc.hold(40)
rc.finish()
scene.frame_set(1210)
cpos = rc.cam.matrix_world.translation.copy()
right = (rc.cam.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()
up = (rc.cam.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
tgt = Vector((300, 0, 1))
arrow_in = fx.arrow(tgt + up * 0.25 - right * 0.3, tgt + up * 0.25 + right * 0.3, 1205, until=1239)
arrow_out = fx.arrow(tgt + right * 9.0, tgt + right * 10.0, 1205, until=1239)
bpy.ops.mesh.primitive_cube_add(size=0.2, location=tgt + right * 0.9 - up * 0.1)
behind = bpy.context.active_object
behind.name = "CueBehind"
bpy.ops.mesh.primitive_cube_add(size=0.16, location=cpos.lerp(behind.location, 0.5))   # covers it, clear of the rest
wall = bpy.context.active_object
wall.name = "CueWall"
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=tgt - right * 0.6)
casing = bpy.context.active_object
casing.name = "CueCasing"
casing.data.materials.append(bpy.data.materials.new("CueCasingMat"))
casing.material_slots[0].material.use_nodes = True
bpy.ops.mesh.primitive_cube_add(size=0.15, location=tgt - right * 0.6)
inside = bpy.context.active_object
inside.name = "CueInside"
bpy.ops.mesh.primitive_cube_add(size=0.2, location=tgt - up * 0.45)
offr = bpy.context.active_object
offr.name = "CueOffRender"
for fr_, hide in ((1199, False), (1200, True), (1241, False)):
    offr.hide_render = hide
    offr.keyframe_insert("hide_render", frame=fr_)
fx.xray_fade([casing], 1201, frames=4, to_alpha=0.0)
for ob in (behind, inside, offr):
    fx.highlight_pulse(ob, 1215)
cl = [cues.cue("CT", "arrow", "arrow in", arrow_in, rc.cam, [1210, 1220, 1230]),
      cues.cue("CT", "arrow", "arrow out", arrow_out, rc.cam, [1210, 1220, 1230]),
      cues.cue("CT", "pulse", "pulse behind", behind, rc.cam, [1215, 1218]),
      cues.cue("CT", "pulse", "pulse inside", inside, rc.cam, [1215, 1218]),
      cues.cue("CT", "pulse", "pulse off-render", offr, rc.cam, [1215, 1218])]
warn = cues.check(scene, cl, log=None)
got = {w["label"]: w["message"] for w in warn}
vis_back = not any(o.hide_viewport for o in (wall, casing, behind, inside, offr, arrow_in, arrow_out))
ok = set(got) == {"arrow out", "pulse behind", "pulse off-render"} and "never shows" in got["arrow out"] \
    and "CueWall" in got["pulse behind"] and "render hides it" in got["pulse off-render"] and vis_back
print(f"{'PASS' if ok else 'FAIL'} cue check       flagged {sorted(got)} (want arrow out, pulse behind, pulse "
      f"off-render; not the arrow in the picture or the part seen through the x-rayed casing); viewport "
      f"visibility restored: {vis_back}" + ("" if ok else "".join(f"\n      {m}" for m in got.values())))
results.append(dict(case="cue_check", ok=ok, warnings=list(got.values())))

# --- the wing-fuel film's render (2026-11-24): a push whip into the subject, a pulse lighting the previous shot, the
#     danger grade's dark floor band, frame_check with no cut list, x-ray fades that flash across objects
import tempfile  # noqa: E402

from zdstyle import look  # noqa: E402


def cam_path(rig):
    pts = []
    for fr in range(rig.start, rig.end + 1):
        scene.frame_set(fr)
        pts.append(rig.cam.matrix_world.translation.copy())
    return pts


def enters(pts, ob):
    """Does the camera's frame-to-frame path enter ob's box (checked at 10 points between every two frames)?"""
    cs = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo_ = [min(c[i] for c in cs) for i in range(3)]
    hi_ = [max(c[i] for c in cs) for i in range(3)]
    return any(all(lo_[i] <= p[i] <= hi_[i] for i in range(3))
               for a, b in zip(pts, pts[1:]) for p in (a.lerp(b, k / 10) for k in range(11)))


def box(name, loc, size):
    bpy.ops.mesh.primitive_cube_add(size=size, location=loc)
    o = bpy.context.active_object
    o.name = name
    return o


def notes_of():
    return json.loads(scene.get("zd_build_notes", "[]"))


# whip room: WR1's push whip-out would fly through WRNose (the 777's nose), WR2's push whip-in would start behind
# WRWall, WR4's orbit whip-in would sweep through WRPillar; WR2's whip-out, WR3's whips have room and keep the default
tmpd = tempfile.mkdtemp(prefix="zd_test_")
if "zd_built" in scene:
    del scene["zd_built"]
nose = box("WRNose", (400, -4.0, 1.0), 1.0)
wall = box("WRWall", (420, -15.0, 1.0), 1.0)
pillar = box("WRPillar", (460 + 10 * math.sin(math.radians(35)), -10 * math.cos(math.radians(35)), 1.0), 1.0)
wr = dict(look=dict(era="2026"), start=1400, _frame_plan=os.path.join(tmpd, "frame_plan.json"), shots=[
    dict(name="WR1", frames=30, target=[400, 0, 1], dist=10, az=0, el=0, lens=35, transition_in="start", move="push"),
    dict(name="WR2", frames=30, target=[420, 0, 1], dist=10, az=0, el=0, lens=35, transition_in="whip",
         whip_kind="push", move="push"),
    dict(name="WR3", frames=30, target=[440, 0, 1], dist=10, az=0, el=0, lens=35, transition_in="whip",
         whip_kind="push", move="push"),
    dict(name="WR4", frames=30, target=[460, 0, 1], dist=10, az=0, el=0, lens=35, transition_in="whip",
         whip_kind="orbit", whip_dir="right", move="push")])
w1, w2, w3, w4 = zb.build(wr)
wn = [n for n in notes_of() if n.startswith("WHIP")]
p1, p2, p3, p4 = cam_path(w1), cam_path(w2), cam_path(w3), cam_path(w4)
d_end1 = (p1[-1] - Vector((400, 0, 1))).length
d_whip1 = (p1[-12] - Vector((400, 0, 1))).length                 # where WR1's 11-frame whip-out starts
d_start3 = (p3[0] - Vector((440, 0, 1))).length
ang4 = math.degrees(math.atan2(p4[0].x - 460, -p4[0].y))          # WR4's first frame: how far round its orbit
ok = not enters(p1, nose) and not enters(p2, wall) and not enters(p4, pillar) \
    and d_whip1 / d_end1 > 1.3 and abs(d_start3 - 20) < 0.01 and 15 < ang4 < 32 and len(wn) == 3 \
    and any(n.startswith("WHIP WR1 out") and "WRNose" in n for n in wn) \
    and any(n.startswith("WHIP WR2 in") and "WRWall" in n for n in wn) \
    and any(n.startswith("WHIP WR4 in") and "WRPillar" in n for n in wn)
print(f"{'PASS' if ok else 'FAIL'} whip room       out of the nose/wall/pillar: {not enters(p1, nose)}/"
      f"{not enters(p2, wall)}/{not enters(p4, pillar)}; WR1 whip-out still x{d_whip1 / d_end1:.2f}, WR4 orbits "
      f"{ang4:.1f} deg, WR3 untouched (starts {d_start3:.2f} m out, want 20)" + "".join(f"\n      {n}" for n in wn))
results.append(dict(case="whip_room", ok=ok, notes=wn, whip1=d_whip1 / d_end1, orbit4=ang4, start3=d_start3))

# the frame plan for frame_check: written beside the plan, its cuts land on the markers at --fps 30
fpj = json.load(open(wr["_frame_plan"]))
cut_ok = [wr["start"] + round(e["t0"] * 30) for e in fpj] == [r.start for r in (w1, w2, w3, w4)] \
    and [wr["start"] + round(e["t1"] * 30) - 1 for e in fpj] == [r.end for r in (w1, w2, w3, w4)] \
    and [e["whip_in"] for e in fpj] == [False, True, True, True] \
    and [e["whip_out"] for e in fpj] == [True, True, True, False]
print(f"{'PASS' if cut_ok else 'FAIL'} frame plan      {[(e['name'], e['f0'], e['f1'], e['whip_in']) for e in fpj]}")
results.append(dict(case="frame_plan", ok=cut_ok, plan=fpj))

# whip end margin (the hyperloop film, 2026-11-28): S07's push whip-out ended millimetres short of Pod_LA's skin; its
# path, tested only up to its end, met nothing, and the 5.8 cm clip start cut into the pod (a black cut frame). The path
# now goes on past its far end by the end margin: the cut frame's blur, 2 x the clip start, max(0.1 m, 5 % of the way).
# EM1's default push and EM4's orbit end 1.5 cm short of a wall / post: both must come back shortened, every keyed
# frame and the cut frame's blur out of the clip's reach. EM2's wall is 1 m past its push's end: untouched. EM3's steep
# push (x2 in 4 frames) ends 0.5 m short of a wall, past 2 x the clip + 5 % of its way, but its cut frame's blur alone
# carries the camera into it. Then a build: EB1's default push whip-out ends 1.5 cm short of EBWall, a WHIP note.
from zdstyle import clearance, easing  # noqa: E402

EMF = 1900                                      # these rigs' frames; x 700-780 is clear of every other case
shut = scene.render.motion_blur_shutter         # the builds above set the engine's START shutter


def em_pos(r, **kw):
    s = {k: (Vector(v) if isinstance(v, Vector) else v) for k, v in r.s.items()}
    s.update(kw)
    return CameraRig.pose(s)[0]


def path_to_end(r, kind, amount):
    """The path the check walked before 2026-11-28: from the framing to the whip-out's far end and no further."""
    if kind == "push":
        return [em_pos(r), em_pos(r, dist=r.s["dist"] / amount)]
    return [em_pos(r, az=r.s["az"] + amount * i / clearance.CHORDS) for i in range(clearance.CHORDS + 1)]


def old_hit(pts, f):
    with clearance.RenderView(scene) as rv:
        return clearance._first_hit(scene, rv.at(f), pts)[1]


def cam_at(r, f, sub=0.0):
    scene.frame_set(f, subframe=sub)
    return r.cam.matrix_world.translation.copy()


def near(ob, p):
    """Point p's signed distance from ob's surface (m): + outside, - inside (a closed mesh, normals out)."""
    mw = ob.matrix_world
    _ok, loc, nor, _i = ob.closest_point_on_mesh(mw.inverted() @ p)
    w = mw @ loc
    d = (p - w).length
    return d if (p - w).dot(mw.to_3x3().inverted().transposed() @ nor) >= 0 else -d


def wall(name, x, y_face):
    """A 1 m cube across a camera that looks along +y from y = -10, its near face at y_face."""
    return box(name, (x, y_face + 0.5, 1.0), 1.0)


def post_past_orbit(name, r, amount, n, gap, size=0.2):
    """A cube `gap` past an orbit whip-out's far end, square on to its last keyed step (where the blur carries on)."""
    end = em_pos(r, az=r.s["az"] + amount)
    u = (end - em_pos(r, az=r.s["az"] + amount * easing.ease("whip_depart")((n - 1) / n))).normalized()
    o = box(name, end + u * (gap + size / 2), size)
    o.rotation_euler = (0, 0, math.atan2(u.y, u.x))
    bpy.context.view_layer.update()
    return o


def em_case(name, x, kind, amount, n, make):
    r = CameraRig(name, target=(x, 0, 1), dist=10.0, az=0, el=0, lens=35, start=EMF)
    ob = make(r)
    before = old_hit(path_to_end(r, kind, amount), r.frame)
    room = clearance.whip_room(scene, r, kind, amount, True, (r.frame, r.frame + n))
    r.whip_depart(kind, amount=room["amount"], frames=n)
    r.finish()
    clear = min(near(ob, cam_at(r, f)) for f in range(r.start, r.end + 1))     # every keyed frame of the whip
    return dict(rig=r, ob=ob, room=room, before=before, clear=clear, blur_end=near(ob, cam_at(r, r.end, shut)))


d36 = 10 / P["whip_depart"]["scale"]
em = {
    "EM1": em_case("EM1", 700, "push", P["whip_depart"]["scale"], 11, lambda r: wall("EMWall1", 700, -d36 + 0.015)),
    "EM2": em_case("EM2", 720, "push", P["whip_depart"]["scale"], 11, lambda r: wall("EMWall2", 720, -d36 + 1.0)),
    "EM3": em_case("EM3", 740, "push", 2.0, 4, lambda r: wall("EMWall3", 740, -5.0 + 0.5)),
    "EM4": em_case("EM4", 760, "orbit", 70.0, 11, lambda r: post_past_orbit("EMPost4", r, 70.0, 11, 0.015))}
raw3 = CameraRig("EM3raw", target=(740, 0, 1), dist=10.0, az=0, el=0, lens=35, start=EMF)   # EM3 unshortened
raw3.whip_depart("push", amount=2.0, frames=4)
raw3.finish()
raw3_in = cam_at(raw3, raw3.end, shut).y - (-4.5)          # > 0: its cut frame's blur ends inside EMWall3
clip0 = em["EM1"]["rig"].cam.data.clip_start
need = 2 * clip0 + clearance.END_MIN                        # the least room the camera keeps, its blur included
e1r, e2r, e3r, e4r = (em[k]["room"] for k in ("EM1", "EM2", "EM3", "EM4"))
em_ok = {
    "EM1": em["EM1"]["before"] is None and e1r["hit"] == "EMWall1" and 0 < e1r["gap"] < 0.02
    and e1r["amount"] < P["whip_depart"]["scale"],
    "EM2": e2r["hit"] is None and e2r["amount"] == P["whip_depart"]["scale"],
    "EM3": em["EM3"]["before"] is None and e3r["hit"] == "EMWall3" and e3r["amount"] < 2.0
    and e3r["gap"] > 2 * clip0 + max(clearance.END_MIN, clearance.END_FRAC * e3r["travel"])
    and e3r["carry"] > e3r["gap"] and raw3_in > 0,
    "EM4": em["EM4"]["before"] is None and e4r["hit"] == "EMPost4" and 0 < e4r["gap"] < 0.02 and e4r["amount"] < 70}
for k in em_ok:
    em_ok[k] = em_ok[k] and em[k]["clear"] >= need and em[k]["blur_end"] >= need
# the build: its WHIP note for a whip-out whose far end is inside the end margin
del scene["zd_built"]
eb_wall = wall("EBWall", 780, -d36 + 0.015)
eb = dict(look=dict(era="2026"), start=1950, cue_check=False, _frame_plan=os.path.join(tmpd, "frame_plan_eb.json"),
          shots=[dict(name="EB1", frames=30, target=[780, 0, 1], dist=10, az=0, el=0, lens=35, transition_in="start",
                      beats=[["hold", 18]]),
                 dict(name="EB2", frames=30, target=[780, 0, 1], dist=10, az=0, el=0, lens=35, transition_in="whip",
                      whip_kind="push", move="push")])
eb1, eb2 = zb.build(eb)
en = [n for n in notes_of() if n.startswith("WHIP")]
eb_clear = min(near(eb_wall, cam_at(eb1, f)) for f in range(eb1.start, eb1.end + 1))
eb_blur = near(eb_wall, cam_at(eb1, eb1.end, shut))
eb_ok = len(en) == 1 and en[0].startswith("WHIP EB1 out") and "short of EBWall, inside the" in en[0] \
    and eb_clear >= need and eb_blur >= need
scene.frame_set(EMF)
ok = all(em_ok.values()) and eb_ok
lines = [f"{'ok  ' if em_ok[k] else 'BAD '}{k} {em[k]['room']['kind']} {em[k]['room']['planned']:.3g} -> "
         f"{em[k]['room']['amount']:.3g}: meets {em[k]['room']['hit']} (old check: {em[k]['before']}), far end "
         + (f"{em[k]['room']['gap'] * 100:.1f} cm short of it" if em[k]['room']['gap'] is not None else "clear")
         + f", end margin {em[k]['room']['end_margin']:.2f} m (blur {em[k]['room']['carry']:.2f}); camera "
         f"{em[k]['clear']:.2f} m clear, its cut frame's blur {em[k]['blur_end']:.2f} (want >= {need:.2f})"
         for k in em]
lines.append(f"EM3's unshortened twin: its cut frame's blur ends {raw3_in:.2f} m inside EMWall3")
lines.append(f"{'ok  ' if eb_ok else 'BAD '}build: EB1 {eb_clear:.2f} m clear, blur {eb_blur:.2f}; notes {en}")
print(f"{'PASS' if ok else 'FAIL'} whip end margin a whip-out ending inside its end margin comes back shortened"
      + "".join(f"\n      {ln}" for ln in lines))
results.append(dict(case="whip_end_margin", ok=ok, rows={k: dict(ok=em_ok[k], gap=em[k]["room"]["gap"],
                                                                 amount=em[k]["room"]["amount"],
                                                                 end_margin=em[k]["room"]["end_margin"],
                                                                 clear=em[k]["clear"], blur_end=em[k]["blur_end"])
                                                         for k in em}, raw3_in=raw3_in, build_notes=en))

# a pulse is kept inside its shot: PS2's pulse on its frame 0 would light PS1's last frame (START shutter), its red
# pulse on frame 28 would fall into whatever follows
del scene["zd_built"]
psb = box("PSBox", (480, 0, 1), 0.3)
ps = dict(look=dict(era="2026"), start=1600, cue_check=False, shots=[
    dict(name="PS1", frames=30, target=[480, 0, 1], dist=3, lens=35, transition_in="start", move="push"),
    dict(name="PS2", frames=30, target=[480, 0, 1], dist=3, lens=35, transition_in="cut", move="push",
         fx=[["pulse", "PSBox", 0], ["pulse", "PSBox", 28, "danger_red"]])])
s1, s2 = zb.build(ps)
pm = psb.material_slots[0].material.node_tree.nodes
fy, fr_ = pm["zd_pulse_fcfc18_mix"].inputs["Fac"], pm["zd_pulse_e15351_mix"].inputs["Fac"]
before_cut = max(fx._value_at(fy, s1.end + t) for t in (0.0, 0.25, 0.5))
peak_y = fx._value_at(fy, s2.start + 2)
after_end = max(fx._value_at(fr_, s2.end + 1 + t) for t in (0.0, 0.25, 0.5, 1.0))
last_lit = fx._value_at(fr_, s2.end)
pn = [n for n in notes_of() if n.startswith("PULSE")]
ok = before_cut == 0.0 and abs(peak_y - 0.85) < 1e-6 and after_end == 0.0 and last_lit > 0 and len(pn) == 2 \
    and "frame 0 -> 2" in pn[0] and "frame 28 -> 23" in pn[1]
print(f"{'PASS' if ok else 'FAIL'} pulse in shot   PS1's last frame {before_cut:.3f} (want 0), PS2 peak on frame 2 "
      f"{peak_y:.2f}; the red pulse ends in the shot (last frame {last_lit:.3f}, after it {after_end:.3f})"
      + "".join(f"\n      {n}" for n in pn))
results.append(dict(case="pulse_in_shot", ok=ok, notes=pn, before_cut=before_cut, after_end=after_end))

# the void floors' own light (2026-11-25) and the danger grade: build.py's floor_rig keeps every light but suns off the
# floors (an old RGB-to-BW floor upgraded and included), ZD_FloorSun lights only them, the open read is their divisor
# and they wear the void's gradient; the studio key's red then leaves their weights at luminance, while a sun of the
# scene's own that reaches them is still followed
del scene["zd_built"]
old = bpy.data.materials.new("OldVoidFloor")
old.use_nodes = True
ont = old.node_tree
ont.nodes.clear()
o_out, o_dif = ont.nodes.new("ShaderNodeOutputMaterial"), ont.nodes.new("ShaderNodeBsdfDiffuse")
o_s2r, o_bw = ont.nodes.new("ShaderNodeShaderToRGB"), ont.nodes.new("ShaderNodeRGBToBW")
o_div, o_em = ont.nodes.new("ShaderNodeMath"), ont.nodes.new("ShaderNodeEmission")
o_div.operation = "DIVIDE"
ont.links.new(o_dif.outputs[0], o_s2r.inputs[0])
ont.links.new(o_s2r.outputs["Color"], o_bw.inputs[0])
ont.links.new(o_bw.outputs[0], o_div.inputs[0])
ont.links.new(o_div.outputs[0], o_em.inputs["Strength"])
ont.links.new(o_em.outputs[0], o_out.inputs["Surface"])
bpy.ops.mesh.primitive_plane_add(size=2, location=(520, 0, 0))
old_ob = bpy.context.active_object
old_ob.data.materials.append(old)
dg = dict(look=dict(era="2026", floor_z=0.0, floor_xy=[500, 0], lights_target=[500, 0, 1]), start=1700,
          cue_check=False, shots=[
              dict(name="DG1", frames=20, target=[500, 0, 1], dist=4, lens=35, transition_in="start", move="push"),
              dict(name="DG2", frames=20, target=[500, 0, 1], dist=4, lens=35, transition_in="cut", move="push",
                   grade="danger"),
              dict(name="DG3", frames=20, target=[500, 0, 1], dist=4, lens=35, transition_in="cut", move="push")])
g1, g2, g3 = zb.build(dg)
key = bpy.data.objects["ZD_Key"]
k_norm = [fc_at(key.data, "color", g1.start, i) for i in range(3)]
k_red = [fc_at(key.data, "color", g2.start, i) for i in range(3)]
dot = lambda a, b: sum(x * y for x, y in zip(a, b))
floors = look.floor_objects(scene)
fsun = bpy.data.objects.get(look.FLOOR_SUN)
others = [o for o in scene.objects if o.type == "MESH" and o not in floors]
areas = [o for o in scene.objects if o.type == "LIGHT" and o.data.type != "SUN"]
upgraded = old.node_tree.nodes.get(look.FLOOR_NODE) is not None and not any(
    n.type == "RGBTOBW" for n in old.node_tree.nodes) and old.get(look.FLOOR_TAG)
reads = {f.name: f.material_slots[0].material.get("zd_floor_open_read") for f in floors}
divs = {f.name: look._floor_parts(f.material_slots[0].material)[2].inputs[1].default_value for f in floors}
painted = [f.name for f in floors if f.material_slots[0].material.node_tree.nodes.get("zd_floor_void_ramp")]
ok = (len(floors) >= 3 and old_ob in floors and upgraded and fsun is not None
      and all(look.reaches(fsun, f) for f in floors) and not any(look.reaches(fsun, o) for o in others)
      and not any(look.reaches(L, f) for L in areas for f in floors)
      and all(look.reaches(L, o) for L in areas for o in others)
      and all(r is not None and 0.05 < r < 3.0 and abs(divs[n] - 0.985 * r) < 1e-4 for n, r in reads.items())
      and len(painted) == len(floors) - 1)
print(f"{'PASS' if ok else 'FAIL'} floor rig       {len(floors)} floors (the old one upgraded: {bool(upgraded)}) lit "
      f"only by {fsun.name if fsun else None} ({fsun.data.energy if fsun else 0:.3f}) and the world, {len(areas)} area "
      f"lights kept off them and on the {len(others)} other meshes; open reads "
      f"{sorted({round(r, 3) for r in reads.values() if r})}; {len(painted)} wear the void's gradient (the old one has "
      f"no colour node)")
results.append(dict(case="floor_rig", ok=ok, reads=reads, upgraded=bool(upgraded), painted=painted))

def weights_at(m, fr):
    """The floor's channel weights on frame fr: their keys, or their value when nothing keyed them."""
    s = look.floor_weights_socket(m)
    fcs = [fc for fc in own_fcurves(m.node_tree) if fc.data_path == s.path_from_id("default_value")]
    return [round(next(fc for fc in fcs if fc.array_index == i).evaluate(fr) if fcs else s.default_value[i], 4)
            for i in range(3)]


wts = {f.name: [weights_at(f.material_slots[0].material, fr) for fr in (g1.start, g2.start, g3.start)]
       for f in floors}
studio_left = all(max(abs(a - b) for w in ws for a, b in zip(w, look.LUMA)) < 1e-3 for ws in wts.values())
# a sun of the scene's own as the key, reaching the floors (the wing-fuel film's way): it replaces the floor sun, and
# its red is followed
sk = bpy.data.objects.new("SunKeyT", bpy.data.lights.new("SunKeyT", "SUN"))
scene.collection.objects.link(sk)
sk.data.energy = 3.0
sk.rotation_euler = (math.radians(40), 0, math.radians(30))
look.floor_rig(scene, frame=g1.start, verbose=False)
no_floor_sun = bpy.data.objects.get(look.FLOOR_SUN) is None
white_s = tuple(sk.data.color)
fx.tint_light(sk, g2.start, "danger_red")
v = look.floor_follow_key(scene, sk, g2.start, white_s)
red_s = tuple(sk.data.color)
followed = v is not None and abs(dot(v, red_s) - dot(look.LUMA, white_s)) < 2e-3 \
    and max(abs(a - b) for a, b in zip(v, look.LUMA)) > 0.1
bpy.data.objects.remove(sk, do_unlink=True)
look.floor_rig(scene, frame=g1.start, verbose=False)            # the floor sun back, for what follows
ok = studio_left and no_floor_sun and followed and bpy.data.objects.get(look.FLOOR_SUN) is not None
print(f"{'PASS' if ok else 'FAIL'} danger floor    the studio key's red left the {len(wts)} floors' weights at "
      f"luminance: {studio_left}; a sun key of the scene's own replaced the floor sun: {no_floor_sun}, and its red "
      f"reads {dot(v, red_s) if v else 0:.3f} vs the white's {dot(look.LUMA, white_s):.3f} (plain luminance "
      f"{dot(look.LUMA, red_s):.3f}); weights {[round(x, 4) for x in v] if v else None}")
results.append(dict(case="danger_floor", ok=ok, studio_left=studio_left, sun_followed=followed,
                    weights=[round(x, 4) for x in v] if v else None))

# xray_mix.py finds the fades from or to opaque (not the restore on a cut, not a fade between two see-through values)
spec_x = importlib.util.spec_from_file_location("zd_xray_mix", os.path.join(os.path.dirname(HERE), "xray_mix.py"))
xm = importlib.util.module_from_spec(spec_x)
spec_x.loader.exec_module(xm)
found = {(e["f0"], e["f1"]): e for e in xm.find_fades()}
want_f = {(70, 78), (500, 508), (600, 608), (1201, 1205)}
ok = want_f <= set(found) and not any(f0 == 560 for f0, _ in found) \
    and found[(500, 508)]["before"] > 0.999 and found[(500, 508)]["after"] < 0.01 \
    and abs(found[(600, 608)]["after"] - 0.2) < 1e-3 and skin.name in found[(500, 508)]["objects"]
print(f"{'PASS' if ok else 'FAIL'} xray fades      xray_mix finds {sorted(found)} (want {sorted(want_f)} among them, "
      f"not the restore on 560)")
results.append(dict(case="xray_fades", ok=ok, found=sorted(found)))

# --- the Padma film (2026-11-27): every crash-in stood still for a frame, then its settle drift snapped back (it landed
#     at rest and the drift starts at -0.0100 ln a frame at once). A crash-in now lands the way the next move starts:
#     moving back into the settle drift or a pull whip (the curve as measured, re-keyed by that move), at rest before a
#     hold, the +0.03 ln/s filler drift or a push whip. Read from the keyed cameras: each crash-in's frames on the curve
#     it should have, the speed jump at the hand-over no bigger than the moves' own changes between frames, the log
#     rewritten with the keys (one entry a frame, each the keyed pose) and the end framing unchanged
from zdstyle import easing  # noqa: E402

N_CR, TOT_CR = P["crash_in"]["frames"], math.log(P["crash_in"]["scale"])
want_steps = {e: [TOT_CR * v for v in easing.velocity(e, N_CR)] for e in ("crash_in", "crash_in_rest")}
land = [("CL1", "settle drift", lambda r: r.drift(20), "crash_in"),
        ("CL2", "pull whip", lambda r: r.whip_depart("pull"), "crash_in"),
        ("CL3", "hold", lambda r: r.hold(6), "crash_in_rest"),
        ("CL4", "filler drift", lambda r: r.filler(10), "crash_in_rest"),
        ("CL5", "push whip", lambda r: r.whip_depart("push"), "crash_in_rest"),
        ("CL6", "hook_crash_in", None, "crash_in")]           # templates.hook_crash_in: crash-in, drift 40
land_rows, lines = [], []
for k, (name, what, then, want) in enumerate(land):
    tgt = (200 + 4 * k, 0, 1)
    if then is None:
        r = templates.hook_crash_in(name, tgt, dist=2.0, start=3000)
    else:
        r = CameraRig(name, target=tgt, dist=2.0 * P["crash_in"]["scale"], el=5, lens=24, start=3000)
        r.crash_in()
        then(r)
        r.finish()
    e = image_curve(r)[:, 0]                           # ln magnification of the subject plane, frame to frame
    err = max(abs(a - b) for a, b in zip(e[:N_CR], want_steps[want]))
    d2 = np.diff(e)
    jump = abs(d2[N_CR - 1]) / max(np.abs(d2[N_CR // 2:N_CR - 1]).max(), np.abs(d2[N_CR:N_CR + 3]).max())
    log_frames = [f for f, _ in r.log] == list(range(3000, r.end + 1))
    off = 0.0
    for f, s in r.log:
        scene.frame_set(f)
        off = max(off, (r.cam.matrix_world.translation - CameraRig.pose(s)[0]).length)
    scene.frame_set(3000 + N_CR)
    end_d = (r.cam.matrix_world.translation - Vector(tgt)).length
    ok_k = err < 2e-4 and jump <= 1.0 and log_frames and off < 1e-5 and abs(end_d - 2.0) < 1e-4
    land_rows.append(dict(shot=name, then=what, landing=want, curve_err=float(err), jump=round(float(jump), 3),
                          log_frames=log_frames, log_off=off, end_dist=end_d, ok=ok_k))
    lines.append(f"{'ok  ' if ok_k else 'BAD '}{name} then {what:13s} lands {'moving back' if want == 'crash_in' else 'at rest'}"
                 f": last steps {e[N_CR - 2]:+.4f} {e[N_CR - 1]:+.4f} | {e[N_CR]:+.4f}, off its curve {err:.1e}, "
                 f"hand-over jump {jump:.2f}x (<= 1), log {'one a frame' if log_frames else 'BROKEN'} "
                 f"({off:.1e} m off the keys), end {end_d:.4f} m (want 2.0)")
ok = all(x["ok"] for x in land_rows)
print(f"{'PASS' if ok else 'FAIL'} crash landing   each crash-in lands the way its next move starts"
      + "".join(f"\n      {ln}" for ln in lines))
results.append(dict(case="crash_landing", ok=ok, rows=land_rows))

# --- the filler drift (2026-11-29, the Mumbai film): build.py filled every shot's leftover frames with a +0.03 ln/s
#     drift, forward from its first frame, so a pull-out that eased to rest turned round and crept back in until the cut
#     (S21: a pull whip-in, pull x0.8 in 50 frames inout_sine, 16 frames left before a cut: ~2.5 % back in). The filler
#     now goes the way the shot's last move went and eases in from that move's last step. Built by build.py and read
#     back from the keyed cameras: FD1 S21; FD2 a push; FD3 a pull then a hold (passed on); FD4 a pan (forward, as
#     before); FD5 a zoom out; FD6 the settle drift; FD7 a crash-in (it still lands at rest); FD8 a pull, and FD9, a jump
#     cut that continues it with no beats (default_beats' filler) before a pull whip-out; FD10 a pull whip-in with no
#     beats; FD11 S44, the last shot, 5 frames left. Every filler step goes its way, the hand-over is no bigger than the
#     moves' own changes between frames, a filler of 8 frames or more ends at 0.03 ln/s, and FD9 starts at FD8's speed.
from zdstyle.timing import beat_frames, default_beats  # noqa: E402

if "zd_built" in scene:
    del scene["zd_built"]
FDS = max([3400] + [m.frame + 50 for m in scene.timeline_markers])


def fd_shot(name, x, frames, tr, **kw):
    return dict(name=name, frames=frames, target=[x, 0, 1], dist=2, lens=35, az=0, el=0, transition_in=tr, **kw)


fd_plan = dict(look=dict(era="2026"), start=FDS, cue_check=False, shots=[
    fd_shot("FD1", 300, 78, "whip", whip_kind="pull", beats=[["pull", 0.8, 50, "inout_sine"]]),
    fd_shot("FD2", 304, 40, "cut", beats=[["push", 1.3, 24, "inout_sine"]]),
    fd_shot("FD3", 308, 40, "cut", beats=[["pull", 0.8, 20, "inout_sine"], ["hold", 4]]),
    fd_shot("FD4", 312, 40, "cut", beats=[["pan", 0.2, 20, "inout_sine"]]),
    fd_shot("FD5", 316, 40, "cut", beats=[["zoom_lens", 26, 20, "out_quad"]]),
    fd_shot("FD6", 320, 40, "cut", beats=[["drift", 20]]),
    fd_shot("FD7", 324, 40, "cut", beats=[["crash_in"]]),
    fd_shot("FD8", 328, 30, "cut", beats=[["pull", 0.85, 12, "out_quad"]]),
    dict(name="FD9", frames=20, target=[0, 0, 0], dist=1, lens=24, transition_in="jumpcut", move="hold",
         **{"continue": True}),
    fd_shot("FD10", 332, 30, "whip", whip_kind="pull", move="hold"),
    fd_shot("FD11", 336, 67, "whip", whip_kind="tilt", beats=[["pull", 0.85, 50, "inout_sine"]])])
want_fd = dict(FD1=-1, FD2=1, FD3=-1, FD4=1, FD5=-1, FD6=-1, FD7=1, FD8=-1, FD9=-1, FD10=-1, FD11=-1)
fd_rate = P["filler_drift"]["rate_ln_s"] / config.FPS_REAL


def fd_jump(before, fill):
    """Speed change at the hand-over over the biggest change between frames in the last move's second half and the
    filler's first steps (as crash landing), with a floor of 2e-6 ln a frame for two steady drifts meeting."""
    d2 = np.diff(np.array(list(before) + list(fill)))
    kk = len(before)
    own = max(np.abs(d2[kk // 2:kk - 1]).max(initial=0.0), np.abs(d2[kk:kk + 3]).max(initial=0.0), 2e-6)
    return float(abs(d2[kk - 1]) / own)


try:
    fd_rigs, fd_err = zb.build(fd_plan), ""
except SystemExit as e:
    fd_rigs, fd_err = [], str(e)
fd_rows, lines, prev_fill = [], [], []
for k, (sh, r) in enumerate(zip(fd_plan["shots"], fd_rigs)):
    nxt = fd_plan["shots"][k + 1] if k + 1 < len(fd_plan["shots"]) else None
    span = sh["frames"] - 1
    win = min(11, span // 2) if sh["transition_in"] == "whip" else 0
    dep = min(11, span // 2) if nxt and nxt["transition_in"] == "whip" else 0
    fixed = [b for b in sh.get("beats") or default_beats(sh.get("move", "push"), span - win - dep) if b[0] != "filler"]
    k0 = win + sum(beat_frames(b) for b in fixed)
    n = span - dep - k0
    e = image_curve(r)[:, 0]                           # ln magnification of the subject plane, frame to frame
    fill = e[k0:k0 + n]
    w = want_fd[sh["name"]]
    before = prev_fill if k0 == 0 else e[k0 - (beat_frames(fixed[-1]) if fixed else win):k0]
    jump = fd_jump(before, fill)
    against = float(min(x * w for x in fill))
    end_ok = n < P["filler_drift"]["ramp_frames"] or abs(fill[-1] - w * fd_rate) < 3e-6
    extra = ""
    ok_k = len(fill) == n and against > -1e-7 and fill.sum() * w > 0 and jump <= 1.0 and end_ok
    if sh["name"] == "FD7":                            # the crash-in keeps its at-rest landing before the filler
        cerr = max(abs(a - b) for a, b in zip(e[:N_CR], want_steps["crash_in_rest"]))
        ok_k &= cerr < 2e-4
        extra = f", the crash-in on its at-rest curve within {cerr:.1e}"
    if sh["name"] == "FD9":                            # the jump cut carries FD8's speed on
        carry = abs(fill[0] - prev_fill[-1])
        ok_k &= carry < 1e-5
        extra = f", starts {carry:.1e} off FD8's last step"
    fd_rows.append(dict(shot=sh["name"], want=w, frames=n, first=float(fill[0]), last=float(fill[-1]),
                        total=float(fill.sum()), jump=round(jump, 3), against=against, ok=bool(ok_k)))
    lines.append(f"{'ok  ' if ok_k else 'BAD '}{sh['name']:4s} {n:2d} frames {'in ' if w > 0 else 'out'}: last move "
                 f"{before[-1]:+.5f} | filler {fill[0]:+.5f} .. {fill[-1]:+.5f} (x{math.exp(fill.sum()):.4f}), "
                 f"hand-over jump {jump:.2f}x (<= 1), never against it: {against > -1e-7}{extra}")
    prev_fill = fill
ok = not fd_err and len(fd_rows) == len(fd_plan["shots"]) and all(x["ok"] for x in fd_rows)
print(f"{'PASS' if ok else 'FAIL'} filler drift    each shot's leftover frames drift the way its last move went "
      f"{fd_err}" + "".join(f"\n      {ln}" for ln in lines))
results.append(dict(case="filler_drift", ok=ok, error=fd_err, rows=fd_rows))

# --- cam_clearance.py looks at each shot's cut frame where its shutter closes (2026-11-29, after the hyperloop film):
#     the cut frame's blur carries the camera on past its last key, so a whip-out whose last frame is clear can still
#     blur into what it heads for, and no whole frame shows it. CC1: an engine push whip-out (x2 in 4 frames, whip_out
#     set as build.py sets it) ending 0.5 m short of a wall, its blur ~0.39 m into it; CC2: the same whip shortened by
#     whip_room; CC3: a hand-made camera (two LINEAR keys, LINEAR extrapolation, no whip_out, Blender's own 0.1 m clip)
#     ending 0.4 m short of a wall and blurring 0.35 m into it; CC4: its twin with CONSTANT extrapolation (it stops at
#     its last key). cam_clearance.py runs on these four shots alone and must flag CC1 and CC3 there, and nothing else.
import runpy  # noqa: E402

from zdstyle.camera import own_fcurves  # noqa: E402

CCF = max([3200] + [m.frame + 50 for m in scene.timeline_markers])     # past every marker the cases above made
blur = clearance.blur_frames(scene)
cc_end = bpy.data.objects.new("CCEnd", bpy.data.cameras.new("CCEnd"))  # the frame after each shot (not checked)
scene.collection.objects.link(cc_end)
cc_marks = []


def cc_bind(cam, f0, f1):
    for f, c in ((f0, cam), (f1 + 1, cc_end)):
        m = scene.timeline_markers.new(f"CC{f}", frame=f)
        m.camera = c
        cc_marks.append(m)


def cc_rig(name, x, shorten, f0):
    r = CameraRig(name, target=(x, 0, 1), dist=10.0, az=0, el=0, lens=35, start=f0)
    w = wall(name + "Wall", x, -4.5)
    amount = clearance.whip_room(scene, r, "push", 2.0, True, (f0, f0 + 4))["amount"] if shorten else 2.0
    r.whip_depart("push", amount=amount, frames=4)
    r.finish()
    r.cam["whip_out"] = True
    cc_bind(r.cam, r.start, r.end)
    return r.cam, w, r.end


def cc_hand(name, x, extrapolation, f0):
    ob = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scene.collection.objects.link(ob)
    ob.data.lens = 35
    ob.rotation_euler = (math.pi / 2, 0, 0)                 # looks along +y
    for f, y in ((f0, -12.0), (f0 + 4, -6.0)):
        ob.location = (x, y, 1.0)
        ob.keyframe_insert("location", frame=f)
    for fc in own_fcurves(ob):
        fc.extrapolation = extrapolation
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    w = wall(name + "Wall", x, -5.6)
    cc_bind(ob, f0, f0 + 4)
    return ob, w, f0 + 4


def cc_pos(cam, f, sub=0.0):
    scene.frame_set(f, subframe=sub)
    return cam.matrix_world.translation.copy()


cc = {"CC1": cc_rig("CC1", 800, False, CCF), "CC2": cc_rig("CC2", 820, True, CCF + 10),
      "CC3": cc_hand("CC3", 840, "LINEAR", CCF + 20), "CC4": cc_hand("CC4", 860, "CONSTANT", CCF + 30)}
cc_json = os.path.join(tmpd, "clearance_cc.json")
argv_keep = sys.argv
sys.argv = [argv_keep[0], "--", "--shots", ",".join(cc), "--first", str(CCF), "--last", str(CCF + 40),
            "--json", cc_json]
try:
    runpy.run_path(os.path.join(os.path.dirname(HERE), "cam_clearance.py"), run_name="cam_clearance")
finally:
    sys.argv = argv_keep
got = {}
for fl in json.load(open(cc_json))["flags"]:
    got.setdefault(fl["shot"], []).append([fl["frame"], fl["sub"], fl["kind"]])
want = {"CC1": [[cc["CC1"][2], blur, "INSIDE"]], "CC3": [[cc["CC3"][2], blur, "INSIDE"]]}
geo = {k: (near(w, cc_pos(cam, f1)), near(w, cc_pos(cam, f1, blur)), 2 * cam.data.clip_start)
       for k, (cam, w, f1) in cc.items()}
geo_ok = blur > 0 and geo["CC1"][0] > geo["CC1"][2] and geo["CC1"][1] < 0 and geo["CC2"][1] >= need \
    and geo["CC3"][0] > geo["CC3"][2] and geo["CC3"][1] < 0 and geo["CC4"][1] > geo["CC4"][2]
for m in cc_marks:
    scene.timeline_markers.remove(m)
scene.frame_set(CCF)
ok = got == want and geo_ok
lines = [f"{k}: last frame {g[0]:.2f} m clear of {cc[k][1].name} (TOUCH under {g[2]:.2f}), its cut frame's blur "
         f"ends {g[1]:+.2f} m (- inside); flagged {got.get(k, [])} (want {want.get(k, [])})" for k, g in geo.items()]
print(f"{'PASS' if ok else 'FAIL'} clearance blur  cam_clearance.py looks where each cut frame's shutter closes"
      + "".join(f"\n      {ln}" for ln in lines))
results.append(dict(case="clearance_blur", ok=ok, got=got, want=want, geometry=geo))

if JSON_OUT:
    json.dump(results, open(JSON_OUT, "w"), indent=1)
allok = all(r["ok"] for r in results)
print("ALL PASS" if allok else "SOME FAILED")
if SAVE:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(SAVE))
if not allok:
    sys.exit(1)
