"""Re-renders single frames of a film with its final render settings, into a folder of their own (never over the
frames), to fix what frame_check.py flags; or lists what is animated across a frame that flickers.

    blender -b scene.blend --factory-startup [-P project_render_setup.py] -P fix_frames.py -- OUT_DIR \\
        start:435,1307 [end:2298] [center:2931,2932] [diag:2931,2932,2933] [--frames renders/frames] [--name f_####]

Run the setup script the full render used (if it had one) before this one, so the re-render matches it: samples,
resolution, colour management, output format. Each frame renders through the camera of the timeline marker it
falls under, to OUT_DIR/<name>_<mode>.png (f_0435_start.png).

start:F,...   the shutter opens on the frame (motion blur position START): the fix for a shot's FIRST frame smeared
              by something that steps into place on the cut, which a centred shutter also samples a moment before.
              The deep-sea film's 9 smeared first frames (S02, F06, F07, B10, B11, L01, L06, E01, E02) were fixed
              this way: on S02 the hero's root stepped 20 degrees on the cut frame.
end:F,...     the shutter closes on the frame (END): the fix for a shot's LAST frame smeared by something that starts
              moving after it, toward the next shot (a jump keyed BEZIER or LINEAR, which a centred shutter partly
              sees and START sees more of; a camera that holds after its last key). The deep-sea W01's last frame
              (2298: the hero's spine pose keyed BEZIER into the cut) went from a step of 1.98 out of the frame
              before (CENTER, 3.7 under START) to 0.02.
center:F,...  the shutter centred on the frame, as a CENTER render made it: reproduces a flagged frame, and proves the
              settings match the full render before you swap anything in (on the deep-sea film: mean difference 0.00,
              a few values one level off, the same as between two re-renders)
diag:F,...    no render: every animated value that changes across these frames, with the keys near them and their
              interpolation (C constant, L linear, B bezier). Each change is labelled "steps at F" (a CONSTANT key
              jumps it on frame F) or "slides F-G" (it moves between the two frames, where an open shutter sees it);
              sliding ones are listed first. A step on a shot's first frame smears it under a centred shutter; a
              slide after a shot's last frame smears that frame (a little under CENTER, more under START). Each diag:
              is its own group: diag:434,435,436 diag:2297,2298,2299.
--frames X    compare each re-render with the frame of the same number in X (a folder or a pattern like
              renders/frames/f_####.png): mean difference of the RGB, 0-255. A center: render of an untouched frame
              should give about 0.
--name P      the output name, #### replaced by the frame number (default f_####)

To swap a fix in, keep the original first, then check again and re-run the finish:
    mkdir -p renders/frames_smeared && mv renders/frames/f_0435.png renders/frames_smeared/
    cp OUT_DIR/f_0435_start.png renders/frames/f_0435.png
    python3 frame_check.py renders/frames --plan camera_plan.json
"""
import bpy, os, re, sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts, want, pos = {}, {}, []
i = 0
while i < len(argv):
    a = argv[i]
    if a.startswith("--"):
        opts[a[2:]] = argv[i + 1]
        i += 2
        continue
    k, colon, v = a.partition(":")
    if colon and k == "diag":
        want.setdefault(k, []).append(sorted(int(x) for x in v.split(",") if x))
    elif colon and k in ("start", "center", "end"):
        want.setdefault(k, []).extend(int(x) for x in v.split(",") if x)
    else:
        pos.append(a)
    i += 1
if not pos and set(want) - {"diag"}:
    sys.exit("fix_frames.py: give the output folder first, e.g. -- renders/fix start:435")

sc = bpy.context.scene
r = sc.render
OUT = os.path.abspath(bpy.path.abspath(pos[0])) if pos else None
NAME = opts.get("name", "f_####")


def named(f):
    return re.sub(r"#+", lambda m: f"{f:0{len(m.group(0))}d}", NAME) if "#" in NAME else f"{NAME}{f:04d}"


def iter_fcurves(idblock):
    """F-curves animating this ID: its own slot of a layered action (Blender 4.4+; an object and its light or shape
    keys can share one action), else a classic action's F-curves."""
    ad = getattr(idblock, "animation_data", None)
    if not ad or not ad.action:
        return []
    act = ad.action
    slot = getattr(ad, "action_slot", None)
    if getattr(act, "layers", None) and slot is not None:
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                cb = strip.channelbag(slot) if hasattr(strip, "channelbag") else None
                if cb is not None:
                    out.extend(cb.fcurves)
        return out
    try:
        return list(act.fcurves)
    except Exception:
        return [fc for layer in getattr(act, "layers", []) for strip in layer.strips for cb in strip.channelbags
                for fc in cb.fcurves]


def how_it_changes(fc, fr, vals):
    """'slides a-b' where the value moves between two listed frames on a LINEAR or BEZIER segment (a shutter open
    there sees the motion), 'steps at b' where a CONSTANT key jumps it on frame b."""
    out = []
    keys = sorted(fc.keyframe_points, key=lambda k: k.co.x)
    moved_by_modifier = any(not m.mute for m in fc.modifiers)          # camrig's handheld noise, cycles, ...
    for (fa, va), (fb, vb) in zip(zip(fr, vals), zip(fr[1:], vals[1:])):
        if abs(vb - va) <= 1e-4:
            continue
        left = [k for k in keys if k.co.x <= fa + 1e-4]
        if moved_by_modifier:
            out.append(f"slides {fa}-{fb} (modifier)")
        elif (left and left[-1].interpolation != "CONSTANT") or (not left and fc.extrapolation == "LINEAR"):
            out.append(f"slides {fa}-{fb}")
        else:
            out.append(f"steps at {next((round(k.co.x, 2) for k in keys if fa < k.co.x <= fb), fb)}")
    return out


for fr in want.get("diag", []):
    rows = []
    for coll in (bpy.data.objects, bpy.data.lights, bpy.data.materials, bpy.data.worlds, bpy.data.node_groups,
                 bpy.data.shape_keys, bpy.data.cameras, bpy.data.scenes, bpy.data.meshes, bpy.data.curves):
        for idb in coll:
            for fc in iter_fcurves(idb):
                vals = [fc.evaluate(f) for f in fr]
                if max(vals) - min(vals) > 1e-4:
                    how = how_it_changes(fc, fr, vals)
                    keys = [f"{k.co.x:g}{k.interpolation[0]}" for k in fc.keyframe_points
                            if fr[0] - 3 <= k.co.x <= fr[-1] + 3]
                    rows.append((not any(h.startswith("slides") for h in how), f"{idb.name}", fc.data_path,
                                 f"{idb.name} {fc.data_path}[{fc.array_index}] {[round(v, 4) for v in vals]} "
                                 f"{', '.join(how)}; keys near: {keys}"))
    for *_, line in sorted(rows):
        print(f"FIX diag: {line}", flush=True)
    n_slide = sum(1 for r in rows if not r[0])
    print(f"FIX diag: {len(rows)} animated values change across frames {fr}, {n_slide} of them sliding "
          f"(listed first; drivers not included)", flush=True)

renders = [(m, f) for m in ("start", "center", "end") for f in want.get(m, [])]
if renders:
    os.makedirs(OUT, exist_ok=True)
    if getattr(r.image_settings, "media_type", "IMAGE") != "IMAGE" or r.image_settings.file_format == "FFMPEG":
        if hasattr(r.image_settings, "media_type"):
            r.image_settings.media_type = "IMAGE"
        r.image_settings.file_format = "PNG"
        r.image_settings.color_mode = "RGB"
        print("FIX: the scene's output was a video; writing PNG stills instead", flush=True)
    if not r.use_motion_blur:
        print("FIX: motion blur is off in this scene, so start:, end: and center: render the same", flush=True)
    print(f"FIX: {r.resolution_x}x{r.resolution_y} at {r.resolution_percentage}%, engine {r.engine}, "
          f"motion blur {r.use_motion_blur} shutter {r.motion_blur_shutter} position {r.motion_blur_position} "
          f"-> {OUT}", flush=True)

ref_pat = None
if "frames" in opts:
    ref_pat = bpy.path.abspath(opts["frames"])
    if os.path.isdir(ref_pat):
        ref_pat = os.path.join(ref_pat, NAME + r.file_extension)


def diff(a_path, b_path):
    """Mean absolute RGB difference of two images, 0-255, or None if they don't compare."""
    import numpy as np
    ims = []
    try:
        for p in (a_path, b_path):
            im = bpy.data.images.load(p, check_existing=False)
            px = np.empty(im.size[0] * im.size[1] * im.channels, np.float32)
            im.pixels.foreach_get(px)
            ims.append((tuple(im.size), im.channels, px))
            bpy.data.images.remove(im)
    except (RuntimeError, OSError):
        return None
    (sa, ca, pa), (sb, cb, pb) = ims
    if sa != sb:
        return None
    pa, pb = pa.reshape(-1, ca)[:, :3], pb.reshape(-1, cb)[:, :3]
    return float(np.abs(pa - pb).mean() * 255.0)


markers = sorted([m for m in sc.timeline_markers if m.camera], key=lambda m: m.frame)
pos0 = r.motion_blur_position
for mode, f in renders:
    r.motion_blur_position = mode.upper()
    sc.frame_set(f)
    under = [m for m in markers if m.frame <= f]
    if under:
        sc.camera = max(under, key=lambda m: m.frame).camera
    r.filepath = os.path.join(OUT, f"{named(f)}_{mode}{r.file_extension}")
    bpy.ops.render.render(write_still=True)
    line = f"FIX: frame {f} ({mode}, camera {sc.camera.name if sc.camera else None}) -> {r.filepath}"
    if ref_pat:
        ref = (re.sub(r"#+", lambda m: f"{f:0{len(m.group(0))}d}", ref_pat) if "#" in ref_pat
               else ref_pat % f if "%" in ref_pat else ref_pat)
        d = diff(r.filepath, ref) if os.path.isfile(ref) else None
        line += f"; vs {os.path.basename(ref)}: " + ("no match to compare" if d is None else f"mean difference {d:.2f}")
    print(line, flush=True)
r.motion_blur_position = pos0
if renders:
    print(f"FIX: {len(renders)} frames in {OUT}; nothing in the scene or the frames folder was changed", flush=True)
