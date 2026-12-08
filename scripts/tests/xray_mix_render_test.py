"""End-to-end render test of xray_mix.py on a casing made of two objects (a skin and an inner trim layer, faded by one
xray call, like the 777's wing skin over its trim panels): `run` finds the fade, renders its two held passes in fresh
Blender processes and mixes them into the film's frames. (About 40 small EEVEE frames: a few minutes.)

    $ZPY -I $ZD/scripts/tests/xray_mix_render_test.py OUT_DIR [--samples 16] [--pct 25]

1. In Blender (this file runs itself there): the casing round a red block on the void, fx.xray_fade from alpha 1 to
   0.25 over 8 frames on frame 10 on both objects; the trim's origin sits nearer the camera than the skin's, so EEVEE's
   object order draws it last; the "film" frames 9..19 rendered as the engine builds them (OUT/frames), the scene saved.
2. xray_mix.py run OUT/xm_scene.blend OUT/xray --dest OUT/frames --keep OUT/replaced.
3. Checks: the listing holds the one fade 10:18 with both materials; frames 10..17 in OUT/frames are the mix
   w * before + (1 - w) * after (linear light, to a level) and the rendered ones moved to OUT/replaced; 9, 18, 19 left
   alone. Reported, not judged: how far the plain fade frames were from the mix (the cross-object flash the mix
   removes; it depends on EEVEE's object order and may be small in a scene this simple).
"""
import json
import os
import subprocess
import sys

BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
HERE = os.path.dirname(os.path.abspath(__file__))
F_FADE, N_FADE, TO = 10, 8, 0.25


def _args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    out = os.path.abspath(a[0] if a and not a[0].startswith("--") else "xray_mix_render_test")
    opt = {a[i][2:]: a[i + 1] for i in range(len(a) - 1) if a[i].startswith("--")}
    return out, int(opt.get("samples", 16)), int(opt.get("pct", 25))


def blender_part(out, samples, pct):
    import bmesh
    import bpy
    sys.path.insert(0, os.path.dirname(HERE))
    from zdstyle import fx, templates
    from zdstyle.camera import CameraRig
    from zdstyle.look import hex_to_linear

    scene = bpy.context.scene
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    templates.setup(scene, preview=pct / 100, era="2026", target=(0, 0, 1), floor=0.0)
    scene.eevee.taa_render_samples = samples

    def mat(name, hexcol):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = \
            hex_to_linear(hexcol)
        return m

    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0, location=(0, 0, 1.0))
    skin = bpy.context.active_object
    skin.name = "XMSkin"
    skin.scale = (1.4, 0.62, 0.55)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    skin.data.materials.append(mat("XMSkinMat", "#F2F2F2"))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0, location=(0, 0, 1.0))
    trim = bpy.context.active_object
    trim.name = "XMTrim"
    trim.scale = (1.32, 0.56, 0.49)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    trim.data.materials.append(mat("XMTrimMat", "#6E7378"))
    rig = CameraRig("XM", target=(0, 0, 1.0), dist=3.6, az=18, el=10, lens=35, start=F_FADE - 1)
    rig.hold(N_FADE + 4)
    rig.finish()
    scene.camera = rig.cam
    scene.frame_set(F_FADE - 1)
    # the trim's origin toward the camera (its mesh moved back, so it stays inside the skin): EEVEE sorts blended
    # objects by origin, so it is drawn after the skin, over it, the moment both leave alpha 1
    toward = (rig.cam.matrix_world.translation - trim.matrix_world.translation).normalized() * 0.8
    bm = bmesh.new()
    bm.from_mesh(trim.data)
    for v in bm.verts:
        v.co -= toward
    bm.to_mesh(trim.data)
    bm.free()
    trim.location = trim.location + toward
    bpy.ops.mesh.primitive_cube_add(size=0.34, location=(-0.32, 0.0, 0.95))
    bpy.context.active_object.data.materials.append(mat("XMBlock", "#D0302A"))
    fx.xray_fade([skin, trim], F_FADE, frames=N_FADE, to_alpha=TO)
    scene.frame_start, scene.frame_end = F_FADE - 1, F_FADE + N_FADE + 1
    scene.render.filepath = os.path.join(out, "frames", "f_####")
    scene.render.use_overwrite = True
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "xm_scene.blend"))
    bpy.ops.render.render(animation=True)
    print("XMTEST scene and plain frames done", flush=True)


def driver(out, samples, pct):
    import shutil
    import numpy as np
    from PIL import Image
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", os.path.abspath(__file__),
                    "--", out, "--samples", str(samples), "--pct", str(pct)], check=True)
    plain = {f: np.asarray(Image.open(os.path.join(out, "frames", f"f_{f:04d}.png")).convert("RGB")).copy()
             for f in range(F_FADE - 1, F_FADE + N_FADE + 2)}
    subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(HERE), "xray_mix.py"), "run",
                    os.path.join(out, "xm_scene.blend"), os.path.join(out, "xray"), "--dest",
                    os.path.join(out, "frames"), "--keep", os.path.join(out, "replaced")], check=True)

    def lin(u):
        c = u.astype(np.float64) / 255.0
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    def srgb(x):
        x = np.clip(x, 0, 1)
        return np.round(255 * np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055))

    fades = json.load(open(os.path.join(out, "xray", "fades.json")))
    wj = json.load(open(os.path.join(out, "xray", str(F_FADE), "weights.json")))
    checks = []
    checks.append(("one fade, both objects", len(fades) == 1 and (fades[0]["f0"], fades[0]["f1"]) ==
                   (F_FADE, F_FADE + N_FADE) and len(fades[0]["materials"]) == 2 and
                   fades[0]["objects"] == ["XMSkin", "XMTrim"], str(fades)))
    errs, flash = [], []
    for f in range(F_FADE, F_FADE + N_FADE):
        w = float(wj["w"][str(f)])
        A = np.asarray(Image.open(os.path.join(out, "xray", str(F_FADE), "before", f"f_{f:04d}.png")).convert("RGB"))
        B = np.asarray(Image.open(os.path.join(out, "xray", str(F_FADE), "after", f"f_{f:04d}.png")).convert("RGB"))
        want = srgb(w * lin(A) + (1 - w) * lin(B))
        got = np.asarray(Image.open(os.path.join(out, "frames", f"f_{f:04d}.png")).convert("RGB")).astype(float)
        errs.append(float(np.abs(got - want).max()))
        flash.append(float(np.sqrt(np.mean((lin(plain[f]) - lin(want.astype(np.uint8))) ** 2))))
    checks.append(("fade frames are the mix", max(errs) <= 1.0, f"largest difference {max(errs):.0f} level(s)"))
    kept = sorted(os.listdir(os.path.join(out, "replaced")))
    checks.append(("plain fade frames kept", kept == [f"f_{f:04d}.png" for f in range(F_FADE, F_FADE + N_FADE)],
                   f"{len(kept)} kept"))
    same = all(np.array_equal(plain[f], np.asarray(Image.open(os.path.join(out, "frames", f"f_{f:04d}.png"))
                                                   .convert("RGB"))) for f in (F_FADE - 1, F_FADE + N_FADE,
                                                                                F_FADE + N_FADE + 1))
    checks.append(("frames outside the fade left", same, f"{F_FADE - 1}, {F_FADE + N_FADE}, {F_FADE + N_FADE + 1}"))
    w_ok = abs(float(wj["w"][str(F_FADE)]) - 1) < 0.05 and float(wj["w"][str(F_FADE + N_FADE - 1)]) < 0.2
    checks.append(("weights follow the fade", w_ok, str([round(float(wj["w"][str(f)]), 2)
                                                        for f in range(F_FADE, F_FADE + N_FADE)])))
    for name, ok, info in checks:
        print(f"{'PASS' if ok else 'FAIL'} {name:30s} {info}")
    print("   the plain fade frames' distance from the mix (linear RMS, the flash it removes): " +
          " ".join(f"f{F_FADE + i} {x:.3f}" for i, x in enumerate(flash)))
    allok = all(ok for _, ok, _ in checks)
    json.dump(dict(ok=allok, checks=[dict(name=n, ok=o, info=i) for n, o, i in checks], flash=flash),
              open(os.path.join(out, "xray_mix_render_test.json"), "w"), indent=1)
    print("ALL PASS" if allok else "SOME FAILED")
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        IN_BLENDER = True
    except ImportError:
        IN_BLENDER = False
    if IN_BLENDER:
        blender_part(*_args())
    else:
        driver(*_args())
