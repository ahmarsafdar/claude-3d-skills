"""X-ray fades without the first-frame flash: each fade's frames rendered twice, with the faded casings' alpha held at
its value before the fade and after it, then mixed per frame by the fade's own curve. From the wing-fuel film
(2026-11-24, ~/WingFuelShort/tools/xray_fix_multi.py), where all 12 fades were fixed this way.

The fault: fx.xray_fade eases a casing's alpha from 1 to its x-ray value over 8 frames. At exactly 1 EEVEE draws the
BLENDED casing like an opaque one; the moment alpha dips under 1 (inside the first fade frame's shutter) it is drawn
blended, and Transparency Overlap off (the engine's setting) only sorts each object's own faces: separate objects are
drawn in object order, not by depth. A casing made of several objects (the 777's wing skin over its trim panels) came
out as white skin patched with grey trim for its first fade frames (frame_check pop at S03 557). A one-layer casing
fading for real is exactly the mix of its two held states, w * before + (1 - w) * after in linear light, with
w = (alpha - after) / (before - after) and alpha averaged over the frame's shutter: that is what this renders.

    # the whole job, through the render queue (one render at a time on this Mac):
    python3 $CINE/scripts/render_queue.py --name xray -- \\
        $ZPY -I $ZD/scripts/xray_mix.py run scenes/film.blend renders/xray --dest renders/frames \\
            [--keep renders/frames_replaced_xray] [--setup tools/render_setup.py ...] [--fades 557:565,1840:1848]
    # or step by step:
    blender -b scenes/film.blend --factory-startup -P $ZD/scripts/xray_mix.py -- list [OUT.json]
    blender -b scenes/film.blend --factory-startup [-P setup.py] -P $ZD/scripts/xray_mix.py -- render OUT before|after F0:F1
    $ZPY -I $ZD/scripts/xray_mix.py blend OUT F0:F1 [...] [--dest renders/frames --keep renders/frames_replaced_xray]

list    every fade from or to opaque in the built film: a ramp of a Principled Alpha (from a held or first key to the
        next CONSTANT key) with one end at 1 and the other at least 0.05 lower. Fades on the same frames are one fade
        (a casing's skin and trim, faded by one xray call). F0 = the ramp's first key, F1 = its held last key.
render  ONE fade and ONE pass per Blender process (refused otherwise): OUT/<F0>/<pass>/f_####.png for F0..F1-1, the
        fade's materials held at their F0 value (before) or F1 value (after), everything else as built; `before`
        also writes OUT/<F0>/weights.json. Several fades in one process left a stale alpha on the wing-fuel film (C01's
        wings rendered opaque in their holds after B07's fade was restored and unmuted).
blend   the mix, OUT/<F0>/mix/f_####.png; with --dest it moves the frames already there to --keep and copies the mix
        in (a frame not rendered yet is placed: a film render that skips frames on disk keeps it).
run     list, then each fade's two passes in fresh Blender processes (passes already on disk and whole are reused),
        then blend. Pass --setup the same render-setting scripts the film render uses (samples, resolution), so the
        mixed frames match their neighbours.
Run it after the film render, or before it when the render skips frames on disk. Then frame_check the film again.
Frames are f_####.png (Blender's f_####); --pattern changes it (Python format, e.g. "frame_{:05d}.png").
A fade that overlaps another fade's frames on other materials: those animate as built in both passes (rare: say so
if `list` shows it).
"""
import json
import os
import subprocess
import sys

BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
HERE = os.path.abspath(__file__)


def _argv():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]


def _fades(args):
    out = []
    for a in args:
        for part in a.split(","):
            if ":" in part and not part.startswith("--"):
                f0, f1 = part.split(":")
                out.append((int(f0), int(f1)))
    return out


def _opts(args):
    """--name value pairs (repeatable: a list)."""
    o = {}
    for i in range(len(args) - 1):
        if args[i].startswith("--"):
            o.setdefault(args[i][2:], []).append(args[i + 1])
    return o


# ---------------------------------------------------------------- in Blender
def _fcurves(idb):
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action:
        return []
    out = []
    for layer in getattr(ad.action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


def _alpha_curves():
    """[(material, fcurve, Principled node)] for every keyed Principled Alpha."""
    import bpy
    found = []
    for m in bpy.data.materials:
        nt = m.node_tree
        if not (m.use_nodes and nt):
            continue
        for n in nt.nodes:
            if n.type != "BSDF_PRINCIPLED":
                continue
            path = n.inputs["Alpha"].path_from_id("default_value")
            for fc in _fcurves(nt):
                if fc.data_path == path:
                    found.append((m, fc, n))
    return found


def _ramps(fc):
    """(f0, f1, a0, a1) for each ramp: from a key that follows a held (CONSTANT) key or is the first, to the next
    CONSTANT key (or the last key)."""
    kps = sorted(fc.keyframe_points, key=lambda k: k.co.x)
    out = []
    i = 0
    while i < len(kps) - 1:
        k = kps[i]
        if k.interpolation == "CONSTANT" or (i > 0 and kps[i - 1].interpolation != "CONSTANT"):
            i += 1
            continue
        j = next((j for j in range(i + 1, len(kps)) if kps[j].interpolation == "CONSTANT"), len(kps) - 1)
        out.append((round(k.co.x), round(kps[j].co.x), k.co.y, kps[j].co.y))
        i = j
    return out


def find_fades():
    """Every fade from or to opaque: [dict(f0, f1, before, after, materials, objects)], by frame."""
    import bpy
    fades = {}
    for m, fc, _n in _alpha_curves():
        for f0, f1, a0, a1 in _ramps(fc):
            if f1 <= f0 or max(a0, a1) < 0.999 or abs(a0 - a1) <= 0.05:
                continue
            e = fades.setdefault((f0, f1), dict(f0=f0, f1=f1, before=a0, after=a1, materials=set()))
            e["materials"].add(m.name)
    users = {}
    for ob in bpy.data.objects:
        for s in getattr(ob, "material_slots", []):
            if s.material is not None:
                users.setdefault(s.material.name, set()).add(ob.name)
    out = []
    for key in sorted(fades):
        e = fades[key]
        e["materials"] = sorted(e["materials"])
        e["objects"] = sorted({o for m in e["materials"] for o in users.get(m, ())})
        out.append(e)
    return out


def faded_alphas(f0, f1):
    """[(material, fcurve, Principled node)] of the fade on f0..f1."""
    hits = []
    for m, fc, n in _alpha_curves():
        if any(r[0] == f0 and r[1] == f1 and max(r[2], r[3]) >= 0.999 and abs(r[2] - r[3]) > 0.05 for r in _ramps(fc)):
            hits.append((m, fc, n))
    return hits


def shutter_mean(fc, f, shutter, samples=9):
    """The fcurve's mean over a START shutter [f, f + shutter]."""
    if not shutter:
        return fc.evaluate(f)
    return sum(fc.evaluate(f + shutter * i / (samples - 1)) for i in range(samples)) / samples


def render(out, which, fades, pattern="f_####"):
    import bpy
    if len(fades) != 1:
        sys.exit("xray_mix: one fade per process (a fresh Blender per fade and pass; several left a stale alpha)")
    if which not in ("before", "after"):
        sys.exit("xray_mix: the pass is before or after")
    f0, f1 = fades[0]
    sc = bpy.context.scene
    hits = faded_alphas(f0, f1)
    if not hits:
        sys.exit(f"xray_mix: no fade from or to opaque on {f0}:{f1} (run `list`)")
    shutter = sc.render.motion_blur_shutter if sc.render.use_motion_blur else 0.0
    d0 = os.path.join(os.path.abspath(out), str(f0))
    os.makedirs(os.path.join(d0, which), exist_ok=True)
    if which == "before":
        ref = max(hits, key=lambda h: abs(h[1].evaluate(f0) - h[1].evaluate(f1)))[1]
        a_b, a_a = ref.evaluate(f0), ref.evaluate(f1)
        w = {f: (shutter_mean(ref, f, shutter) - a_a) / (a_b - a_a) for f in range(f0, f1)}
        json.dump({"ref": ref.id_data.name, "before": a_b, "after": a_a, "shutter": shutter,
                   "materials": sorted({m.name for m, _, _ in hits}),
                   "w": {str(k): round(v, 5) for k, v in w.items()}},
                  open(os.path.join(d0, "weights.json"), "w"), indent=1)
    hold = f0 if which == "before" else f1
    for m, fc, n in hits:
        v = fc.evaluate(hold)
        fc.mute = True
        n.inputs["Alpha"].default_value = v
    print(f"XMIX {f0}:{f1} {which}: {len(hits)} alphas held at their frame-{hold} value", flush=True)
    sc.render.use_overwrite = True
    sc.frame_start, sc.frame_end = f0, f1 - 1
    sc.render.filepath = os.path.join(d0, which, pattern)
    bpy.ops.render.render(animation=True)
    print(f"XMIX DONE {f0}:{f1} {which}", flush=True)


# ---------------------------------------------------------------- outside Blender ($ZPY: numpy, Pillow)
def _to_lin(u8):
    import numpy as np
    c = u8.astype(np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _to_srgb8(lin):
    import numpy as np
    lin = np.clip(lin, 0.0, 1.0)
    c = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    return np.clip(np.round(c * 255.0), 0, 255).astype(np.uint8)


def _whole(path):
    """A PNG that ends with its IEND chunk (not cut short by a stopped render)."""
    try:
        with open(path, "rb") as fh:
            fh.seek(-8, 2)
            return fh.read() == bytes.fromhex("49454e44ae426082")
    except OSError:
        return False


def blend(out, fades, dest=None, keep=None, pattern="f_{:04d}.png"):
    import shutil
    import numpy as np
    from PIL import Image
    for f0, f1 in fades:
        d0 = os.path.join(out, str(f0))
        wj = json.load(open(os.path.join(d0, "weights.json")))
        mix = os.path.join(d0, "mix")
        os.makedirs(mix, exist_ok=True)
        for f in range(f0, f1):
            w = float(wj["w"][str(f)])
            A = np.asarray(Image.open(os.path.join(d0, "before", pattern.format(f))).convert("RGB"))
            B = np.asarray(Image.open(os.path.join(d0, "after", pattern.format(f))).convert("RGB"))
            Image.fromarray(_to_srgb8(w * _to_lin(A) + (1 - w) * _to_lin(B)), "RGB").save(
                os.path.join(mix, pattern.format(f)))
        print(f"mix {f0}-{f1 - 1}: w {[round(float(wj['w'][str(f)]), 2) for f in range(f0, f1)]}", flush=True)
        if dest:
            keep = keep or os.path.join(os.path.dirname(os.path.abspath(dest)), "frames_replaced_xray")
            os.makedirs(keep, exist_ok=True)
            for f in range(f0, f1):
                dst = os.path.join(dest, pattern.format(f))
                if os.path.exists(dst):
                    shutil.move(dst, os.path.join(keep, pattern.format(f)))
                shutil.copy2(os.path.join(mix, pattern.format(f)), dst)
            print(f"   placed in {dest} (frames that were there: {keep})", flush=True)


def run(blend_file, out, opt):
    """list -> two fresh-process passes per fade -> blend."""
    blender = (opt.get("blender") or [BLENDER])[0]
    setups = [x for s in opt.get("setup", []) for x in ("-P", os.path.abspath(s))]
    pattern = (opt.get("pattern") or ["f_{:04d}.png"])[0]
    bl_pattern = pattern.replace("{:04d}", "####").replace("{:05d}", "#####")
    os.makedirs(out, exist_ok=True)
    listing = os.path.join(out, "fades.json")
    subprocess.run([blender, "-b", blend_file, "--factory-startup", "--python-exit-code", "1", "-P", HERE, "--",
                    "list", listing], check=True, stdout=subprocess.DEVNULL)
    fades = json.load(open(listing))
    want = set(_fades(opt.get("fades", [])))
    if want:
        fades = [e for e in fades if (e["f0"], e["f1"]) in want]
    print(f"xray_mix: {len(fades)} fades: " + ", ".join(f"{e['f0']}:{e['f1']} ({', '.join(e['objects'][:3])})"
                                                        for e in fades), flush=True)
    done = []
    for e in fades:
        f0, f1 = e["f0"], e["f1"]
        for which in ("before", "after"):
            d = os.path.join(out, str(f0), which)
            have = all(_whole(os.path.join(d, pattern.format(f))) for f in range(f0, f1))
            if have and (which == "after" or os.path.exists(os.path.join(out, str(f0), "weights.json"))):
                print(f"   {f0}:{f1} {which}: on disk, reused", flush=True)
                continue
            subprocess.run([blender, "-b", blend_file, "--factory-startup", "--python-exit-code", "1", *setups, "-P",
                            HERE, "--", "render", out, which, f"{f0}:{f1}", "--pattern", bl_pattern], check=True)
        done.append((f0, f1))
    dest = (opt.get("dest") or [None])[0]
    keep = (opt.get("keep") or [None])[0]
    blend(out, done, dest, keep, pattern)
    return done


if __name__ == "__main__":
    a = _argv()
    o = _opts(a)
    if a and a[0] == "list":
        try:
            import bpy  # noqa: F401
        except ImportError:
            sys.exit("xray_mix list runs inside Blender: blender -b film.blend -P xray_mix.py -- list [OUT.json]")
        fl = find_fades()
        for e in fl:
            print(f"FADE {e['f0']}:{e['f1']} alpha {e['before']:.3f} -> {e['after']:.3f} on {', '.join(e['objects'])}"
                  f" ({len(e['materials'])} materials)")
        print(f"{len(fl)} fades")
        if len(a) > 1 and not a[1].startswith("--"):
            json.dump(fl, open(a[1], "w"), indent=1)
    elif a and a[0] == "render":
        render(a[1], a[2], _fades(a[3:]), (o.get("pattern") or ["f_####"])[0])
    elif a and a[0] == "blend":
        blend(a[1], _fades(a[2:]), (o.get("dest") or [None])[0], (o.get("keep") or [None])[0],
              (o.get("pattern") or ["f_{:04d}.png"])[0])
    elif a and a[0] == "run":
        run(os.path.abspath(a[1]), os.path.abspath(a[2]), o)
    else:
        sys.exit(__doc__)
